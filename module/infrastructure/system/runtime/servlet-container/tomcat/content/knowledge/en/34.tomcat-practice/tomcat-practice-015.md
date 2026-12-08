# Security Review, Performance Baseline, and Writing Operations Runbooks for Apache Tomcat

## 1. Session Objectives

In the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, learners operate Apache Tomcat as a servlet container for Java web applications: connectors, servlet lifecycle, classloaders, WAR deployment, sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. This lesson in the **Tomcat Practice** chapter brings together three recurring operational disciplines: security reviews, performance baselines, and writing operations runbooks so on-call teams handle incidents consistently.

A Tomcat system is well-operated when its version remains supported and patched; attack surface is minimized; configurations and secrets are securely managed; applications meet SLOs under expected load; logs and metrics suffice to surface issues; and operations teams can restore service using rehearsed procedures.

After this lesson, you will be able to:

- Conduct a security configuration review of Tomcat and deployed WAR applications.
- Audit TLS, connectors, file permissions, Manager, JMX, session cookies, and logging.
- Establish a performance baseline and locate bottlenecks using telemetry.
- Design load tests, soak tests, and post-change verification.
- Author runbooks for 5xx spikes, thread exhaustion, connection pool exhaustion, heap pressure, and deployment failures.
- Document findings with risk ratings, owners, remediation due dates, and closure criteria.

## 2. Preparing the Lab Environment

Use a lab or staging environment configured close to production. Never run load tests, restarts, TLS certificate swaps, or security configuration changes in production without an approved change request and maintenance window.

| Component | Prerequisite |
| --- | --- |
| Tomcat | Exact version, `CATALINA_HOME`, `CATALINA_BASE`, service/container, and listening ports known |
| Java | Vendor, runtime version of the live Tomcat PID, and active JVM options known |
| Application | WAR/version, context path, health endpoint, and a safe business operation |
| Infrastructure | Reverse proxy/load balancer, TLS termination, firewalls, DNS, and node inventory |
| Dependencies | Databases, caches, message brokers, external services, and connection pools |
| Observability | Catalina/application/access logs, metrics, secured JMX or APM |
| Tools | `curl`, appropriate load tool, `jcmd`/JFR where authorized, read access to configs |
| Operations | On-call engineer, change/incident ID, config backups, and rollback plan |

Before measuring, record timestamps, node, PID, versions, artifact, replica count, load configuration, and dependency state. Use non-sensitive test data. Never save passwords, tokens, session IDs, or secrets into logs, screenshots, or reports.

## 3. Layered Security Review

### 3.1. Versions, Patches, and Support Surface

Start by verifying which Tomcat and Java runtimes are actually executing—not merely inspecting installation folders. Record version, build, vendor, `java.home`, `CATALINA_HOME`, `CATALINA_BASE`, PID, startup time, and node. Cross-check Apache Tomcat security/release notes and Java vendor advisories.

Checklist:

- Tomcat branch remains supported and carries the latest relevant security patches.
- Java runtime is vendor-supported with required security updates applied.
- Native libraries, JDBC drivers, frameworks, logging libraries, and WAR dependencies are scanned for CVEs.
- No stale nodes continue serving traffic after rolling deployments.
- Inventory tracks each instance/container image digest and artifact release ID.
- Unpatched exceptions carry an owner, justification, compensating controls, and expiration date.

Never assess security posture solely from a directory name's version number. A patched release may sit on disk while an old PID keeps running classes from the previous build. After patching, verify the fresh PID and its startup log.

### 3.2. Tomcat Service Account and Filesystem Permissions

Run Tomcat under a dedicated service account with least privilege. That account normally needs read access to binaries/configs/WARs and write access to logs and runtime directories such as `work`/`temp`; it does not need OS admin privileges or write access to entire project trees.

Review:

- Service account is not shared with personal accounts or administrator accounts.
- Binaries and config files can be modified only by authorized deployment/admin groups.
- `webapps`/`appBase` denies untrusted users write access to drop WARs or Context descriptors.
- Log directories have appropriate read/write permissions and are never exposed via web roots.
- `work`, `temp`, and upload directories have controlled permissions and disk quotas.
- Secrets, keystores, and credential files are readable only by accounts that need them.
- No backup files, heap dumps, thread dumps, or sensitive configs sit in web-accessible paths.

Example Linux inspection commands (adjust paths and user per instance):

~~~bash
ps -eo user,pid,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
namei -l /opt/tomcat-instance/conf/server.xml
namei -l /opt/tomcat-instance/webapps
find /opt/tomcat-instance/conf -maxdepth 2 -type f -printf '%m %u:%g %p\n'
~~~

`find` above reads file metadata only. Avoid printing secret-containing file contents to terminal output or tickets. On Windows, audit service logon accounts and ACLs using standard admin tools under the same least-privilege principle.

### 3.3. Connectors and Administrative Ports

Inventory every connector, bound interface, port, protocol, and access path. Internal HTTP ports should accept traffic solely from reverse proxies; direct HTTPS ports need TLS and explicit cipher/protocol policies. Enable AJP only when genuinely required, locked down by source address and secret.

Example internal HTTP connector in `server.xml`:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxParameterCount="1000" />
~~~

This suits a co-located reverse proxy. When a proxy or load balancer sits on another machine across a private network, binding `127.0.0.1` will fail; bind to the required private interface and restrict sources with firewalls/security groups. Never bind `0.0.0.0` by default purely for testing convenience.

Audit ports:

- HTTP/HTTPS: open only ports and interfaces required by the chosen architecture.
- AJP: disable if unused; if enabled, restrict interfaces and clients and configure a secret per version requirements.
- Shutdown port: never expose to untrusted networks; disable if your operational model does not use it.
- Manager/Host Manager: keep private; allow only from management networks with least-privilege accounts.
- JMX: expose only inside protected management networks with authentication and encryption per design.
- Debug/remote management ports: enable temporarily only under approved scope and disable immediately afterward.

In Tomcat config, you can disable the shutdown port with `-1` when operations do not stop via port:

~~~xml
<Server port="-1" shutdown="SHUTDOWN">
    <!-- Other instance configuration components -->
</Server>
~~~

Ensure a safe service shutdown path remains via systemd, Windows service wrapper, or orchestrator. Never alter shutdown ports in production without verifying whether service tooling depends on them.

### 3.4. TLS and Reverse Proxies

Confirm where TLS terminates:

1. Tomcat accepts HTTPS directly.
2. Reverse proxy terminates TLS and forwards internal HTTP.
3. Proxy terminates TLS and connects to Tomcat over HTTPS (TLS re-encryption).

In each model, verify certificate chains, hostnames/SANs, expiration dates, allowed protocols/ciphers, truststores if applicable, and how the app identifies original scheme/host. Never add double TLS hops casually without defining each hop's responsibility.

Example HTTPS connector with PKCS12 on Tomcat:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="/etc/tomcat/keystore/app.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET_SOURCE" />
    </SSLHostConfig>
</Connector>
~~~

`REPLACE_WITH_SECRET_SOURCE` is an example placeholder only, not a valid deployment value. Supply passwords through protected secret/config mechanisms aligned with your Tomcat version and org standards; never commit passwords to Git, tickets, or shell history. Keystores need tight read permissions plus certificate rotation and revocation procedures.

When TLS terminates at a proxy, audit forwarded headers and how apps build redirect URLs and cookies. Trust `X-Forwarded-*` solely from trusted proxies; never allow Internet clients to inject forged headers faking scheme, host, or source IP. Configure Tomcat's `RemoteIpValve` or equivalent with explicit internal proxy IP ranges.

TLS checklist:

- Certificates are valid, match hostnames, serve complete chains, and protect private keys.
- Only policy-approved TLS protocols and ciphers compatible with required clients are enabled.
- Plain HTTP redirects or rejects per design; credentials never travel in plaintext.
- HSTS is configured at the right layer and only once all domains/subdomains meet requirements.
- Session cookies carry `Secure`, `HttpOnly`, and appropriate `SameSite`.
- Reverse proxies forward headers solely from trusted boundaries.
- Expiration alerts and renewal/rotation tests exist.

### 3.5. Applications, Sessions, and Sensitive Data

Audit boundaries between Tomcat and WARs:

- Remove sample, demo, docs, examples, or unneeded Manager apps from production.
- Deploy only built and verified artifacts; restrict write access to `appBase`.
- Audit authentication and authorization on administrative and actuator/health endpoints.
- Set secure flags on session cookies; never encode session IDs in URLs.
- Rotate session IDs after authentication per framework/policy to prevent session fixation.
- Ensure logout and timeouts invalidate privileges per contract.
- Never log passwords, access tokens, cookies, session IDs, authorization headers, or unnecessary personal data.
- Enforce size limits, file-type validation, storage location, and permissions on uploads.
- Supply JNDI/DataSources and secrets via managed configuration; never embed credentials in source or WARs.
- Prevent error pages from exposing stack traces, internal paths, or sensitive config to users.

Inspect `CATALINA_BASE/conf/Catalina/localhost`, Context descriptors, and JNDI resources especially carefully: they often hold paths or connection strings. Audit read permissions and backup handling for them.

### 3.6. Logging, Auditing, and Observability Access

Logs must suffice for diagnostics without turning into a secret leak. Verify:

- Catalina and application logs have explicit rotation and retention.
- Access logs capture method, sanitized path, status, duration, required client/proxy identity, and correlation ID.
- Query strings carrying tokens, cookies, or sensitive request payloads are excluded.
- Log directories are never served directly by web servers.
- Node clocks are synchronized with clear timezones (prefer UTC in centralized systems).
- Logs ship to central storage with access controls, integrity protection, and retention.
- Config changes and admin logins maintain required audit trails.
- Alerts define thresholds and owners without leaking sensitive payloads inside alert notifications.

If your log format captures raw request lines or query strings, audit whether the app passes tokens or PII in URLs. Strip sensitive data from URL designs first; log redaction filters are secondary defenses.

## 4. Practicing Configuration Reviews and Recording Findings

### 4.1. Gathering System State

On Linux, these commands identify services, listeners, and processes. Run with least required read permissions without using `root` if your user already has access:

~~~bash
systemctl status tomcat --no-pager
systemctl show tomcat -p MainPID -p ExecStart
ss -ltnp
ps -eo pid,etime,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

The service name `tomcat` and default ports are examples. With multiple instances, match exact Java PIDs, `CATALINA_BASE`, connectors, and ports. In containers, record image digest, container ID, pod UID, node, and in-container PID.

Probe an internal endpoint using a credential-free request:

~~~bash
curl -sS --connect-timeout 3 --max-time 10 \
  -D - -o /dev/null \
  http://127.0.0.1:8080/app/health
~~~

Substitute your context path and endpoint. Never bypass TLS verification when checking HTTPS; if a certificate fails, log the certificate error and investigate chain/hostname/trust.

### 4.2. Maintaining a Security Findings Register

Structure each finding consistently:

| Field | Contents |
| --- | --- |
| Finding ID | SEC-TOMCAT-001 |
| Asset | Node, service, instance, Tomcat/Java version |
| Evidence | File/setting/port/response and timestamp |
| Risk | Critical/High/Medium/Low per policy |
| Impact | What could happen and scope of exposed data/services |
| Recommendation | Concrete, verifiable remediation |
| Owner | Responsible team or individual |
| Due date | Remediation deadline |
| Exception | Risk acceptor and expiration date |
| Retest | Verification result after fix |

Example finding: Manager is reachable from user networks. Evidence consists of routing/firewall rules and access restriction config; risk depends on Manager roles, auth strength, and exposure path. Remediate by restricting source networks, removing excess roles, enforcing strong authentication, and retesting from both admin and user networks. Never record simply "closed port" if another proxy or interface still exposes the path.

### 4.3. Classifying Severity

- **Critical:** exposed paths enabling system compromise or broad data exposure; handle under emergency incident rules.
- **High:** configurations or vulnerabilities likely causing major confidentiality, integrity, or availability impact.
- **Medium:** limited exploitability or requiring chaining with another weakness.
- **Low:** defense-in-depth hardening with no direct exploit risk in current context.

Base ratings on evidence, exposure, exploitability, and business impact rather than intuition. Distinguish misconfigurations from software CVEs or missing evidence.

## 5. Performance Measurement: Baselining Before Tuning

### 5.1. Selecting Meaningful Metrics

Never tune off a single CPU percentage or requests/sec number. A sound baseline tracks:

| Layer | Metrics to Watch | Key Question |
| --- | --- | --- |
| HTTP | Throughput, p50/p95/p99 latency, 4xx/5xx statuses | Are users getting fast, consistent responses? |
| Connector | Current threads, busy threads, max threads, connections, accept queue | Are workers or connection queues congested? |
| JVM | Heap used/committed/max, allocation rate, GC pauses/frequency, thread count | Is memory pressure, GC, or thread growth abnormal? |
| CPU | Process CPU, host/container CPU throttling | Is Java computing, spinning, or CPU-throttled? |
| I/O | Disk latency, log throughput, file descriptors, network | Are logs, disks, or networks bottlenecked? |
| Database | Pool active/idle, waiters, borrow time, query latency | Are Tomcat threads waiting on connections or queries? |
| Session | Active sessions, create/expire rates, session size | Are sessions growing abnormally or eating heap? |
| Dependencies | Cache, broker, downstream latency/errors | Is latency originating in external systems? |

Track p95/p99 per endpoint and time bucket; averages hide slow outliers. Correlate APM data with access logs, JMX, and database/proxy metrics across identical time windows and timezones.

### 5.2. Defining SLOs and Workloads

Before running a load test, specify:

- In-scope endpoints and business workflows.
- Traffic mix by endpoint, method, and payload size.
- Target concurrency or arrival rate.
- Latency p95/p99, error rate, and throughput goals.
- Cache hit/miss ratios, session behavior, and dependency states.
- Warm-up window, steady-state duration, and cooldown interval.
- Abort criteria if error rates, latency, CPU, heap, or downstreams breach safety limits.

Example internal target: p95 under 300 ms, 5xx under 0.1% at 200 requests/second. These are examples only; real SLOs derive from business needs, architecture, and measured baselines. Never apply one blanket threshold to all apps.

### 5.3. Designing a Load Test Suite

A practical progression:

1. **Smoke:** minimal load confirming endpoints and test fixtures work.
2. **Baseline:** low steady load capturing normal latency and resource usage.
3. **Load:** ramp to target load and sustain long enough to stabilize.
4. **Stress:** push cautiously past target load to locate limits in authorized environments only.
5. **Spike:** sharp load burst observing queues, threads, and autoscaling if present.
6. **Soak:** sustained load uncovering leaks, pool exhaustion, unreturned connections, and disk/log growth.
7. **Recovery:** drop load and verify the system returns cleanly to baseline.

Never generate stress tests from an under-resourced generator that becomes the bottleneck itself. Isolate the load generator, sync clocks, log test parameters, and seed test data. Avoid replaying one single account/session across all virtual users when simulating independent users.

### 5.4. Before-and-After Comparison per Change

Every tuning round must change one motivated parameter group, back up prior settings, state a hypothesis, and replay the exact same workload. Compare throughput, p95/p99, error rates, timeouts, CPU/heap/GC/thread/connection pools, host/container resources, dependencies, and soak stability. Improving one number while degrading errors or tail latency is not a win. Preserve before/after data and roll back whenever acceptance criteria fail.

## 6. Tuning Connectors, Thread Pools, and Connection Pools

### 6.1. Connectors Are Not the Only Performance Knob

Tomcat's NIO connector handles socket I/O asynchronously, yet each synchronous request still occupies a worker thread while running application code. Threads often wait on databases, caches, locks, or external services. Raising `maxThreads` when the database pool holds few connections simply queues more waiting threads and worsens latency.

| Attribute | Role | Decision Basis |
| --- | --- | --- |
| `maxThreads` | Worker thread cap for Connector/Executor | Concurrency, CPU cores, I/O wait time, and downstream pool sizes |
| `minSpareThreads` | Minimum idle threads kept warm | Balance warm capacity against memory |
| `maxConnections` | Concurrent connections Connector manages | Connection load, memory, and proxy/client behavior |
| `acceptCount` | Connection backlog when processing hits limits | Backlog tolerance, timeouts, and fast-fail preference |
| `connectionTimeout` | Wait timeout during request read stages | Balance slow clients against held resources |
| `maxParameterCount` | Cap on parsed request parameters | App requirements and abuse mitigation |

Never copy tuning numbers blindly from blogs or unrelated servers. Check defaults for your exact Tomcat version, connector, and executor. Attribute behavior changes across versions and connector types; verify in official configuration reference docs.

Illustrative configuration showing how limits are declared:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000"
    maxParameterCount="1000" />
~~~

These numbers are **not recommended baseline settings**. Before applying values, verify file descriptor limits, RAM, proxy settings, DB pool sizes, and workload shape. When referencing a shared Executor, inspect the Executor config because thread caps live there rather than on individual connectors.

### 6.2. Aligning Limits Across Tiers

Suppose each request needs one database connection for most of its execution. If the connector allows 200 busy workers while the DB pool caps at 20 connections, only around 20 requests use the database concurrently while the rest wait on the pool. Raising connector threads to 500 cannot raise DB throughput; it adds queuing and memory overhead.

Design across the full stack:

- Reverse proxy connection/request limits and timeouts.
- Tomcat connector/executor threads and connections.
- Database pool max size, borrow timeout, and database server capacity.
- Downstream rate limits and timeouts.
- CPU quotas, memory limits, and replica counts.

Avoid identical timeouts at every tier. Layer timeouts cleanly so outer proxies/clients stop waiting once backends exceed budgets, and apps time out downstream calls before holding workers indefinitely. Document end-to-end timeout budgets per flow.

### 6.3. JVM Heap, Garbage Collection, and Native Memory

Size `Xms`/`Xmx` relative to container/host limits and measured live heap. Never set `Xmx` to 100% of container memory: the JVM still needs Metaspace, code cache, thread stacks, direct buffers, TLS/native libraries, and OS overhead.

Java 17/21 typically default to G1 on server configurations, though you should confirm your runtime and latency targets. Avoid switching collectors or stacking GC flags without telemetry evidence. Watch:

- Live heap occupancy after GC and growth trends.
- Allocation rate, GC frequency, and pause durations.
- Metaspace/class counts and post-redeploy classloader leaks.
- Thread counts and stack memory footprint.
- Direct buffers/native memory when connectors or libraries use off-heap memory heavily.
- Container CPU/memory throttling and OOM kills.

If heap climbs after every redeploy, audit lingering threads, static references, JDBC drivers, `ThreadLocal`s, timers, executors, and classloader leaks. Restarts temporarily mask symptoms without fixing retention paths.

## 7. Observing Tomcat via JMX, Logs, and Thread Dumps

### 7.1. JMX Must Be Protected

JMX exposes connector, request processor, thread pool, session manager, and JVM metrics. Enable remote JMX solely on protected management networks with authentication, TLS, and firewall rules; never expose JMX directly to the Internet. Grant read-only roles to monitoring collectors and separate credentials from public configs.

Representative MBean names:

- `Catalina:type=ThreadPool,name="http-nio-8080"`
- `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"`
- `Catalina:type=Manager,context=/app,host=localhost`

Exact ObjectNames and attributes vary by connector, context, Tomcat version, and config. Verify in a secured JConsole/JMX client. Useful fields typically include `currentThreadsBusy`, `currentThreadCount`, `maxThreads`, `connectionCount`, `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent`, and `activeSessions` where provided.

### 7.2. Reading Access Logs and Application Logs Together

Access logs tell you requests reached the connector along with status and duration; application logs explain business logic and dependencies. Join them via correlation IDs and examine:

- Which endpoints show rising 5xx rates?
- Did response time rise before or after database latency increased?
- Did proxies retry, redirect, or time out requests?
- Is one node failing independently of sibling nodes?
- Do exceptions or thread-pool warnings match the exact timestamp?

Never rely on a single access log line to prove business success; status 200 may represent a fallback page or an error payload returned with the wrong status code.

### 7.3. Capturing Thread Dumps Under Congestion

When requests stall and busy thread counts climb, capture thread dumps to see where workers execute or wait. Example JDK command:

~~~bash
jcmd <PID_TOMCAT> Thread.print
~~~

Capture multiple dumps a few seconds apart to tell advancing threads from stalled ones. Safeguard dumps because they may reveal URLs, class names, internal data, or implementation details; never post raw dumps publicly.

For high CPU, combine process CPU, thread dumps, and profiling/JFR to isolate CPU-burning threads. Thread dumps are instantaneous snapshots and do not pinpoint CPU usage alone.

### 7.4. Controlled Use of Java Flight Recorder

JFR captures allocations, lock contention, GC, thread scheduling, and I/O depending on runtime support. Example short diagnostic recording:

~~~bash
jcmd <PID_TOMCAT> JFR.start name=tomcat-diagnostic settings=profile duration=5m filename=/secure-diagnostics/tomcat.jfr
~~~

Verify exact syntax and permissions on your JDK/runtime before running. JFR files can capture sensitive app metadata; save them in access-restricted paths and purge per retention rules. Avoid running heavy profiling profiles continuously in production without measuring overhead.

## 8. What Is a Runbook and How Should It Be Structured?

A runbook is an actionable guide for a specific operational scenario. It should immediately answer: **when to invoke it, impact severity, who owns it, what to inspect, which actions are authorized, when to escalate, and what evidence closes the incident**.

A solid runbook includes:

1. **Title and scope:** service, environment, node/cluster, Tomcat version.
2. **Triggering symptoms:** alerts, status codes, latency thresholds, log patterns.
3. **Severity/impact:** incident classification criteria and user impact.
4. **Access prerequisites:** required accounts, roles, dashboards, log locations, commands.
5. **Safe triage:** read-only checks that do not mutate system state.
6. **Diagnosis:** hypotheses and tests differentiating root causes.
7. **Mitigation:** impact-reducing actions, approvers, and risks.
8. **Recovery:** restoration steps, functional checks, and traffic re-enablement.
9. **Rollback/escalation:** abort criteria, escalation teams, and handoff details.
10. **Evidence/closure:** timestamps, request IDs, metrics, logs, outcomes, and follow-up items.

Keep runbooks under version control, review them after architectural changes, and rehearse them regularly. Every command should state its purpose, required permissions, expected output, and side effects. Avoid commands that wipe logs, clear sessions, kill processes, or alter config without approval and rollback steps.

## 9. Sample Runbook: Application Returning HTTP 5xx or High Latency

### 9.1. Trigger and Impact Assessment

Trigger when any of the following occurs:

- HTTP 5xx rate breaches SLO over a defined window.
- Sustained p95/p99 latency breaches threshold.
- Load balancer marks nodes unhealthy or available replicas drop below minimum.
- Alerts fire for connector thread pool, database pool, or dependency congestion.
- Users report reproducible errors accompanied by request IDs.

Record incident ID, UTC timestamp, affected endpoints, nodes, release version, impacted user share, and recent changes. Classify severity per policy. If compromise or data leak is suspected, launch security incident procedures in parallel.

### 9.2. Non-Mutating Triage

Execute in order:

~~~bash
# 1. Check service status.
systemctl status tomcat --no-pager

# 2. Identify PID and command line.
systemctl show tomcat -p MainPID -p ExecStart
ps -eo pid,etime,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# 3. Inspect listening sockets.
ss -ltnp

# 4. Probe internal endpoint using a safe application URL.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'HTTP=%{http_code} time=%{time_total}\n' \
  http://127.0.0.1:8080/app/health
~~~

Service names, ports, and endpoints are illustrative. Check every node and compare direct probes with public routes. Read Catalina, application, access, and proxy logs for the exact same time window. Avoid restarting immediately before capturing initial evidence unless emergency recovery policy dictates otherwise.

### 9.3. Diagnostic Branching

| Signal | Where to Investigate |
| --- | --- |
| Service stopped/restarting | Exit code, startup logs, OOM kills, XML parse errors, port conflicts |
| Connector not listening | Bind address, port, firewall, connector config, process status |
| 404 on a single context | Context deployment/start state, context path, servlet mapping, Host |
| 502/503 from proxy | Upstream address/health, timeouts, routing, node draining |
| 500 inside application | Exceptions, datasource, JNDI, dependencies, request IDs |
| High busy threads | Thread dumps, downstream waits, lock contention, long requests |
| Exhausted database pool | Active/idle/waiters, leaks, query latency, transactions |
| Abnormal heap/GC | Heap after GC, allocations, JFR, session/classloader retention |
| High CPU | Per-process/thread CPU, hot loops, serialization, compression, GC |
| Rapid disk/log growth | Log rotation, error loops, dumps, temp/upload files |

Branch only based on telemetry. For instance, high `currentThreadsBusy` alone does not prove a connector defect; workers may simply be stalled waiting on a database or external service.

### 9.4. Mitigation and Recovery

Depending on verified evidence, actions may include:

- Drain a degraded node from the load balancer while healthy nodes carry traffic.
- Shed load or temporarily disable an expensive non-critical feature via feature flag.
- Recover degraded dependencies or databases via their respective runbooks.
- Roll back the application artifact if regressions followed a release and the older build fits the current runtime.
- Perform a controlled restart once confirmed appropriate, preserving logs and dumps beforehand.
- Add capacity only after pinpointing the bottleneck and checking downstream limits; avoid arbitrary thread/heap bumps.

After mitigation, verify health endpoints, a representative business flow, auth/sessions, error rates, latency, and dependency metrics. Reintroduce nodes to traffic only after health criteria pass, and continue observing long enough to confirm stability.

### 9.5. Escalation Criteria

Escalate to specialist teams when:

- Signs of unauthorized access, credential leaks, or exploitation appear.
- Multiple nodes fail simultaneously with unclear scope.
- Database/schema changes or irreversible operations are needed.
- JVM crashes, native memory corruption, or platform library bugs occur.
- No safe rollback exists or planned downtime must be declared.
- Mitigation relieves load while root cause remains unknown.

Include incident ID, timeline, node/PID, release ID, URL/status, request IDs, redacted logs, metrics, and actions taken in the handoff. Never send session cookies, tokens, or credentials in escalation channels.

## 10. Sample Runbook: Patching Tomcat

### Pre-Deployment

- Confirm advisory/change ID, target fixed release, and patch rationale.
- Verify Java/Servlet/framework compatibility.
- Verify signatures/checksums, container image digests, and artifacts.
- Back up current configs, prior artifacts, manifests, and rollback instructions.
- Run staging smoke/regression, TLS, JNDI, session, and load tests.
- Identify canary node, drain steps, health gates, and stop-rollout authority.

### During Deployment

1. Drain the node and let in-flight requests complete per policy.
2. Update binaries/images using the verified release.
3. Start Tomcat via standard service/orchestrator tooling.
4. Confirm new PID, Tomcat/Java startup versions, and `CATALINA_BASE`.
5. Check context deployments, logs, TLS, and health/readiness.
6. Run direct smoke tests against the node.
7. Admit canary traffic and watch errors/latency/GC/threads.
8. Advance to the next node once gates pass; halt rollout on regression.

### Post-Deployment

- Confirm every node/replica runs the target version.
- Verify no old nodes remain receiving traffic or sitting outside inventory.
- Archive checksums/digests, PIDs/start times, runtime versions, startup logs, and test results.
- Update SBOM/CVE tracking, inventory, change records, and next patch schedule.
- Close the change after the observation window, documenting any open exceptions.

## 11. Reusable Runbook Template

Adapt this template per service. Replace placeholders with concrete environment details; never embed secrets in runbooks.

~~~text
RUNBOOK_ID: RB-TOMCAT-APP-001
SERVICE: <service-name>
ENVIRONMENT: <staging-or-production>
OWNER: <team-and-oncall>
TOMCAT_VERSION: <supported-version>
JAVA_RUNTIME: <vendor-and-version>
CATALINA_BASE: <instance-path>
CONTEXT_PATH: <application-context>
LOAD_BALANCER: <pool-or-target-group>
HEALTH_ENDPOINT: <safe-health-url>

TRIGGER:
- <alert-name-and-threshold>
- <user-visible-symptom>

IMPACT:
- <affected-users-and-functions>
- <severity-criteria>

ACCESS:
- <approved-dashboard>
- <log-location>
- <read-only-command-access>

TRIAGE:
1. <record-incident-id-and-UTC-time>
2. <check-node-and-process>
3. <check-direct-health-and-public-route>
4. <inspect-logs-and-metrics>

DIAGNOSIS:
- <branch-condition>
- <evidence-to-collect>

MITIGATION:
- <approved-action>
- <owner-or-approval>
- <risk-and-stop-condition>

RECOVERY:
1. <restore-service>
2. <verify-business-flow>
3. <verify-SLO-and-all-nodes>

ROLLBACK:
- <artifact-or-image>
- <configuration-snapshot>
- <rollback-procedure>
- <rollback-stop-condition>

ESCALATION:
- <security/platform/database/vendor-contact>

EVIDENCE:
- <incident-and-change-id>
- <node-PID-runtime-version>
- <request-ID-log-metric>
- <actions-and-timestamps-UTC>
- <closure-and-follow-up-owner>
~~~

Runbooks must include tested, environment-specific commands rather than leaving placeholders behind when published to on-call teams. When commands need elevated privileges, document required roles and approvals without sharing credentials.

## 12. Comprehensive Staging Practice

This lab connects security, performance, and incident response around one sample application.

### Part A — Security Review

1. Record Tomcat/Java versions from the live PID and startup logs.
2. Inventory connectors, interfaces, ports, AJP, shutdown port, Manager, and JMX.
3. Audit the service account and permissions on `conf`, `webapps`, `logs`, `work`, and `temp`.
4. Audit TLS certificates, protocols, forwarded headers, and cookie flags.
5. Audit sample apps, admin endpoints, JNDI bindings, and log redaction.
6. Document at least three findings with severity, evidence, owner, due date, and retest criteria.

### Part B — Performance Baseline

1. Pick three endpoints: health, a read query, and a safe write operation.
2. Define workload mix, concurrency/arrival rate, and SLOs.
3. Execute smoke, baseline, load, and soak runs in an authorized environment.
4. Collect throughput, p95/p99, error rates, busy threads, heap/GC, pools, and downstream latency.
5. Identify a bottleneck using at least two telemetry sources.
6. Tune one parameter based on a hypothesis, replay the exact workload, and compare before/after.
7. Roll back tuning if acceptance criteria fail or any critical metric worsens.

### Part C — Authoring and Rehearsing a Runbook

1. Choose a 5xx spike or high busy-thread scenario.
2. Draft trigger, impact, triage, diagnosis, mitigation, recovery, and escalation sections.
3. Walk through the runbook in staging with another on-call teammate.
4. Measure time from alert to root-cause identification and recovery.
5. Record missing steps, environment mismatches, permission gaps, and hard-to-find details.
6. Update the runbook, increment its version, and schedule the next drill.

## 13. Acceptance Criteria

| Code | Area | Pass Criterion |
| --- | --- | --- |
| S01 | Versions & patches | Verified live Tomcat/Java versions on every node; zero untracked instances |
| S02 | Permissions & surface | Least-privilege service account; connectors/ports/Manager/JMX tightly restricted |
| S03 | TLS & sessions | Certificates, proxy trust, cookie flags, and session behavior satisfy policy |
| S04 | Logging | Rotation/retention, timestamps/correlation IDs enabled; zero leaked secrets |
| P01 | Baseline | Documented workload, SLOs, throughput, p95/p99, error rates, and resource use |
| P02 | Bottleneck | Supported by evidence from metrics/logs/thread dumps or profiler |
| P03 | Tuning | Hypothesis-driven, controlled change with before/after comparison |
| R01 | Runbook | Complete trigger, triage, diagnosis, mitigation, recovery, rollback, escalation |
| R02 | Rehearsal | Independently executable by another operator; outcomes and gaps logged |
| R03 | Audit | Owner, timestamps, change/incident IDs, and traceable evidence recorded |

The lab passes only when all three parts are complete. A checked checklist without supporting evidence or an unrehearsed runbook does not establish operational readiness.

## 14. Applied Exercises

### Exercise 1 — Finding Configuration Weaknesses

A production Tomcat deployment exposes Manager to user networks, opens JMX on a public interface, allows a shared deploy account write access to `webapps`, logs full query strings in access logs, and holds a certificate expiring in 10 days. Prioritize these findings, propose access restrictions and fixes, and define post-fix verification steps. Explain why simply changing the Manager password does not eliminate the full attack surface.

### Exercise 2 — Diagnosing a Performance Bottleneck

Under target load, p95 climbs from 180 ms to 1.8 seconds; `currentThreadsBusy` approaches `maxThreads`, database pool waiters rise, and Tomcat CPU sits at moderate levels. State your hypothesis, list metrics to capture, explain how thread dumps verify what workers are waiting on, and outline coordination with the database team. Explain why raising `maxThreads` can make things worse.

### Exercise 3 — Runbook Drill

One node returns 503 after a deployment while two sibling nodes stay healthy. Execute the staging runbook: drain the node, capture PID/version/logs, inspect contexts and dependencies, decide between rollback or fix, run direct smoke tests, and restore traffic. Record the timeline, operator, request IDs, and incident closure criteria.

**Completion criteria:** learners produce an evidence-backed security review report, a repeatable performance baseline, identify at least one bottleneck from telemetry, and deliver a runbook another on-call engineer can use to diagnose, recover, and hand off an incident safely.

## 15. Official References

1. [Apache Tomcat Security](https://tomcat.apache.org/security.html) — security advisories and patched versions.
2. [Apache Tomcat Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/) — connectors, Host, Context, and configuration components; pick your active Tomcat branch.
3. [Apache Tomcat Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html) — hardening, Manager, access controls, and secure config.
4. [Apache Tomcat Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html) — JMX and monitoring.
5. [Apache Tomcat Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html) — JULI and logging setup.
6. [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/17/jfapi/) — collecting JVM diagnostics.
7. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — what to log and what to scrub from logs.
8. [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — TLS best practices.

*Configuration attributes and documentation URLs depend on your Tomcat branch. Before modifying production, consult documentation for the exact running version and review release notes.*
