# Writing Root Cause Analysis Reports and Verifying Remediation

After an Apache Tomcat incident, restarting the service and seeing HTTP 200 return only proves the system recovered at the moment of that check. It **does not prove you found the root cause**, does not prove any fix will hold long-term, and does not answer why monitoring, deployment pipelines, or system design failed to prevent the outage. If you only write “Tomcat hung, restart fixed it,” the exact same failure will recur when traffic rises, another node rolls out, or JDK/configs change.

**Root Cause Analysis (RCA)** reconstructs events from evidence, identifies the conditions and mechanisms that caused impact, evaluates contributing factors, and defines verifiable corrective actions. In Tomcat environments, an RCA may span JVM/GC, Connector/Executor, classloaders, WAR deployment, sessions, JNDI/DataSources, TLS, file permissions, databases, reverse proxies, container orchestration, or logging pipelines. A strong report connects **symptoms → timeline → evidence → failure mechanism → impact → corrective actions → verification criteria**.

This lesson belongs to the **Troubleshooting** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. The module explores Apache Tomcat architecture and operations as a servlet container for Java web applications, from connectors, servlet lifecycles, classloaders, and WAR deployment to sessions/JNDI, TLS, logging, monitoring, performance, and production incident response. This lesson teaches how to author RCAs suitable for post-incident reviews, change reviews, and recurrence prevention.

**An RCA report is not a narrative assigning blame for who ran what command.** Its purpose is to explain the mechanism by which the system failed, why defense layers did not block or contain the impact, and what organizational changes reduce future probability and blast radius. Reports must remain honest about certainty levels; never promote an unverified hypothesis into a “root cause.”

## 1. An RCA Begins with a Testable Question

A vague note like “Tomcat was slow” is too broad for an RCA. Convert it into an **event bounded by time, components, users, and signals**:

> From 09:12 to 09:34 UTC on November 28, 3 of 8 Tomcat instances in the checkout service saw HTTP p99 jump from 350 ms to 8.2 s; 5xx error rate climbed from 0.2% to 14%. Access logs and thread dumps showed request workers waiting for HikariCP connections; the pool hit 30/30 active with rising pending acquisitions. The remaining instances stayed healthy.

This is a simulated example. It establishes:

- **When:** exact impact window.
- **Where:** service, instance count, Tomcat/application layer.
- **What happened:** quantitative shift in latency and error rate.
- **Who was affected:** checkout requests and user scope.
- **Initial evidence:** thread states and pool metrics.

### Distinguishing Key Concepts

| Concept | Meaning | Tomcat example |
|---|---|---|
| **Symptom** | What users or monitors observe | HTTP 503, timeouts, login loops |
| **Failure mode** | How a component manifests failure | Connector exhausts worker threads |
| **Trigger** | Event exposing a latent condition | Concurrent report queries running post-deploy |
| **Root cause** | Underlying mechanism/condition explaining the outage that can be fixed | Untimed query held connections too long; pool lacked headroom under real concurrency |
| **Contributing factor** | Increases probability, blast radius, or recovery time | Readiness ignored pool saturation; alerts fired late |
| **Detection gap** | Why early detection or diagnostic visibility failed | Missing pending-connection metric or DB wait trace |
| **Recovery action** | Immediate mitigation during the outage | Drain an instance, stop the load-inducing job |
| **Corrective action** | Change addressing the underlying failure mechanism | Optimize query, add timeouts, limit concurrency, size pool analytically |

Restarting Tomcat is a **recovery action**, never a root cause or corrective action on its own.

## 2. RCA Scope: From Single Incident to Systemic Behavior

An RCA should state clearly what is being analyzed:

1. **Incident:** a specific outage with start and end times.
2. **Recurring problem:** a cluster of incidents sharing a failure mode or mechanism.
3. **Change-related failure:** a failure linked to a release, config, or infrastructure change.
4. **Capacity/performance degradation:** service stayed up yet breached SLOs.
5. **Security/data integrity incident:** unauthorized access, data loss, corrupted state, or secret exposure.

Do not merge unrelated incidents solely because both returned HTTP 502. A 502 can stem from an unlistening Connector, upstream resets, proxy timeouts, DNS, TLS, or an unready Context. Where mechanisms differ, write separate RCAs or a problem review with distinct verified causal branches.

### When Is a Formal RCA Needed?

| Situation | Appropriate depth |
|---|---|
| Brief single-node restart, zero user impact, self-recovered | Log event/mini-review and track patterns |
| SLO breach, broad user impact, lost transactions, or downtime | Formal RCA with timeline, impact, and tracked actions |
| Recurring outages “fixed by restart” | Problem investigation spanning the incident cluster |
| Data loss, security/privacy impact, suspected compromise | Incident/security RCA process with evidence preservation |
| Major change rolled back impacting multiple services | Change review paired with RCA if failure occurred |

Internal policies or customer SLAs may mandate an RCA even for minor impact. Follow your organization's reporting deadlines, retention, legal hold, and security procedures.

## 3. Structure of a Reviewable RCA Report

A complete report typically covers:

| Section | Question answered | Output evidence |
|---|---|---|
| Executive summary | What happened, impact, and current status? | 3–6 concise sentences, no speculation |
| Incident metadata | Incident ID, owner, service, version, timestamps, severity | Incident/change source |
| Impact | Who/what was affected, duration, any data loss? | SLOs, request/business counts |
| Timeline | Detection, changes, errors, mitigation, recovery milestones | UTC timestamps + sources |
| Detection/response | How was it caught, and how effective was response? | Alerts, acks, actions |
| Technical analysis | Failure mechanism and causal chain? | Logs, metrics, traces, dumps, configs |
| Root cause | Underlying conditions and proving evidence? | Hypothesis → test → conclusion |
| Contributing factors | What widened or prolonged the outage? | Control gaps, topology |
| Resolution | What restored service? | Change records, verification |
| Corrective actions | How do we reduce recurrence, who owns it, by when? | Action tracker |
| Validation | Pass/fail criteria, tests, and observation window? | Test and monitoring evidence |
| Lessons learned | Which safeguards or processes need improvement? | Review findings |

An RCA may include appendices with redacted stack traces, graphs, config diffs, and queries. **Never embed credentials, session IDs, access tokens, private keys, or personal data** inside reports.

## 4. Defining Incident Window vs. Impact Window

These two windows do not always match:

- **Incident window:** from when system anomalies began until stability/closure.
- **Impact window:** when users or business operations actually experienced degradation.

For example, Tomcat restarted at 09:10 and readiness recovered at 09:12, yet requests were already failing at 09:08 due to DB pool exhaustion. The incident window started at 09:08, not at the restart.

### Establishing Timestamps Across Sources

| Source | Used to determine | Skew/caveats to watch |
|---|---|---|
| LB/Ingress access logs | First failing request, traffic recovery | UTC/timezone, buffering, retries |
| Tomcat access logs | Backend status and duration | `%D` units vary across Tomcat versions |
| Catalina/JULI logs | Lifecycle, Connector, Context events | Rotation, async handlers, clock skew |
| Application logs | Exceptions, business failures | Queue delay, multiline parsing |
| Prometheus/metrics | Error rates, p95/p99, threads, pools | Scrape interval, counter resets |
| Tracing | Downstream latency, DB spans | Sampling and dropped spans |
| Kubernetes/systemd | Restarts, OOM, node/Pod events | Event retention, time precision |
| Change/CI/CD history | Deploys, config edits, secret rotations | Pipeline timestamp vs. actual rollout time |
| Support/customer reports | Real-world UX impact | Delayed reports, sample bias |

Normalize timelines to **UTC**, keeping original timezones if needed. If clocks drift across nodes, proxies, or databases, note the known skew rather than blindly ordering millisecond timestamps.

### Never Define Start Time by the First Alert

Alerts fire late due to evaluation windows, scrape intervals, or thresholds. Locate the earliest metric or log showing the SLI diverging—such as rising 5xx or latency crossing SLO. Alert fire time is a timeline milestone, not the incident start time.

## 5. Measuring Technical and Business Impact

An RCA must quantify **what users lost**, not merely how many threads the JVM held:

| Impact dimension | Example metrics |
|---|---|
| Availability | % successful requests, SLO breach minutes, unavailable backends |
| Latency | Per-endpoint p50/p95/p99, timed-out requests |
| Throughput | RPS before/during/after, queue backlog |
| User impact | Affected users/sessions/tenants, login failures |
| Business impact | Failed checkouts, duplicate orders, pending transactions |
| Data integrity | Missing/corrupt/duplicate records, RPO, data recovery |
| Security/privacy | Exposed data types, access scope, key rotations |
| Operational cost | On-call hours, recovery duration, compute/storage cost |

### Error Rate Calculation Example

Suppose 120,000 logical requests arrived during the impact window, and 16,800 returned 5xx or timed out under the SLI definition:

\[
\text{Error rate}=\frac{16.800}{120.000}\times100=14\%
\]

If access logs show only 9,000 HTTP 5xx entries, check client-side timeouts, LB failures, and requests that never reached Tomcat. **Denominator scope must match numerator scope**; never mix proxy retries and backend attempts into user-request counts without distinguishing them.

### Distinguishing Attempts from Logical Requests

A single logical client request can spawn multiple attempts via browser, gateway, service mesh, or SDK retries. An RCA should report separately:

- User-visible requests / logical operations.
- Backend attempts / connector requests.
- Retry counts and retry sources.
- Business transactions committed successfully.

If Tomcat times out sending the response after the DB already committed an order, “request failed” does not mean “no order was created.” Check authoritative business stores and idempotency keys before claiming data loss or duplicates.

## 6. Preserving Evidence and Handling Sensitive Data

Before cleaning up, restarting, or rotating logs:

- Archive logs covering the incident window from LB, Tomcat, application, JVM, DB, and OS/containers.
- Save relevant metric snapshots/dashboards and trace samples.
- Record release/image digests, JDK/Tomcat versions, config revisions, and deploy history.
- Take thread dumps/JFR/heap dumps only when justified, authorized, and stored securely.
- Log all diagnostic commands/queries executed, actor/role, and timestamps.
- Retain before/after configs and artifact hashes.

### Preserving Evidence Does Not Mean Copying Everything Raw

Heap dumps, thread dumps, access logs, and session stores can contain:

- HTTP `Authorization` headers, cookies, `JSESSIONID`.
- User/tenant IDs, emails, request bodies.
- Database URLs, usernames, tokens, and secrets.
- Query parameters, signed URLs, payment metadata.
- Session contents and object graphs.

Collect only what is needed; store under restricted ACLs, encryption, retention limits, and auditing. Redact before placing into tickets or sharing outside authorized responders. Where forensic integrity is required, follow security/legal hold procedures.

### Integrity and Chain of Custody

For security or audit-grade incidents, record:

- Source file/event, node/pod/container ID, timestamp, and collection method.
- Collector identity, collection time, tool/command/version.
- SHA-256 hashes of artifact snapshots where appropriate.
- Storage location, ACLs, and every copy/transfer.

Never edit raw log files in place to redact them. Make redacted copies for analysis while retaining originals per security and retention policies.

## 7. Building a Reproducible Event Timeline

The timeline is the backbone of the RCA. Every entry should specify **UTC time, event, source, confidence, and impact**:

| UTC | Event | Source | Confidence |
|---|---|---|---|
| 08:55:00 | Release R2 starts on 2/8 nodes | CI/CD deployment event | High |
| 09:03:14 | Report export job starts; concurrency climbs | Scheduler/application logs | High |
| 09:08:20 | DB pool active hits 30/30, pending climbs | Micrometer/Hikari metrics | High |
| 09:09:10 | HTTP p99 exceeds 2 s | Prometheus | High |
| 09:10:02 | Checkout latency alert fires | Alert manager | High |
| 09:12:40 | On-call drains node A and stops export job | Change/command audit | High |
| 09:16:00 | Pool pending drops, p99 recovers | Metrics | High |
| 09:34:00 | Error budget burn returns to baseline | SLO dashboard | Medium/High |

This timeline is simulated. Real milestones carry uncertainty from scrape intervals, queueing, and clock skew. If you cannot verify an event down to `09:03:14`, write `~09:03 UTC` or a time range rather than inventing false precision.

### Timeline Rules

1. Start with **machine-timestamped data**, then layer human actions.
2. Preserve original event references/links rather than pasting isolated lines into spreadsheets.
3. Include start/end times for deploys, drains, restarts, failovers, and config edits.
4. Record expected events that *failed* to happen—such as a missing readiness transition.
5. Distinguish event timestamp from collector-ingestion timestamp.
6. Flag confidence levels or notes whenever sources conflict.
7. Include business-impact milestones, not solely Tomcat lifecycle events.

### Separating Temporal Correlation from Causation

Release R2 deploying right before HTTP 500s **does not prove R2 caused the outage**. The DB might already have degraded, a scheduled job may have coincided, or an independent network partition occurred. Establishing causation requires showing:

- R2 altered a specific behavior or config linked to the failure.
- Failures occurred on changed instances/versions and not (or far less) on an equivalent control group.
- A technical mechanism explains the chain from change to symptom.
- Rollback/fix or reproduction yields predictable results when safely tested.

Without sufficient evidence, state “incident began post-rollout; causal link not yet proven” and keep investigating.

## 8. Building a Causal Graph Instead of Listing Faults

An RCA should illustrate the **chain of conditions and effects**:

~~~mermaid
flowchart TD
    A["Scheduled export runs concurrently across nodes"] --> B["DB query holds connections long"]
    B --> C["Hikari pool hits 30/30"]
    C --> D["Tomcat request threads wait for connections"]
    D --> E["Busy threads climb, queue/latency spikes"]
    E --> F["HTTP timeouts and 5xx"]
    G["Readiness checks only Spring context"] --> H["LB keeps routing to nodes despite saturated pool"]
    H --> F
    I["No alert on pending DB connections"] --> J["Late detection"]
    J --> K["Prolonged impact window"]
    F --> K
~~~

This is a simulated example. The graph separates:

- **Initiating event:** scheduler/export workload spike.
- **Technical mechanism:** queries tying up connections and worker threads.
- **Service failure:** latency and 5xx errors.
- **Control gap:** readiness/alerts missing overload.
- **Impact amplifier:** delayed detection and mitigation.

Not every node in the graph is a “root cause.” An RCA can have **multiple root causes** across layers (e.g. untimed query plus unbounded job concurrency) or one primary cause amplified by contributing factors.

### Root Cause vs. Contributing Factor

Ask: if you removed this single factor while keeping everything else identical, would the outage still happen or remain just as severe?

| Factor | Possible role | How to verify |
|---|---|---|
| Untimed query doing large table scan | Mechanism holding connections | Query plan, DB waits, reproduction |
| Pool max 30 | Capacity ceiling | Load test with concurrency and hold times |
| Scheduler firing simultaneously on all nodes | Trigger / concurrency amplifier | Scheduler logs, cluster lock config |
| Readiness ignores overload | Detection / traffic-control gap | Health group config, probe responses |
| Alert triggers only after 10 min of 5xx | Detection delay | Alert rules and firing history |
| On-call restarts whole cluster | Recovery choice widening blast radius | Command audit, node restart timeline |

Writing “missing monitoring” without naming the missing metric, threshold, and operational decision change yields an unverifiable action.

## 9. Using 5 Whys Bounded by Evidence

5 Whys traces from symptoms to underlying conditions by asking “why?” iteratively. **You do not need exactly five steps**; stop once you reach a testable mechanism paired with an actionable systemic fix. Do not force a single linear chain when reality branches.

### Example: HTTP 503 from Tomcat Worker Saturation

| Why? | Evidence-backed answer |
|---|---|
| 1. Why did users see 503/timeouts? | Tomcat workers failed to finish requests within deadline; LB marked backends unhealthy/timed out. |
| 2. Why couldn't workers keep up? | Thread dumps showed workers blocked waiting for DB pool connections. |
| 3. Why was the DB pool exhausted? | Export queries ran slowly and concurrently across nodes, inflating connection hold times. |
| 4. Why could the workload run concurrently unbounded? | The scheduler lacked cluster-wide single-owner leasing or concurrency caps. |
| 5. Why didn't rollout or load tests catch it? | Tests did not simulate multi-node concurrent schedules; no alerts tracked pending connections or acquisition times. |

The conclusion should not be “developer forgot to tune SQL.” Actionable causes include:

- Job lacked cluster-wide concurrency guards.
- Query lacked indexes, timeouts, or batching.
- Capacity tests failed to mirror production topology.
- Observability missed pool waits and thread blocking.

Verify each branch independently via DB query plans, scheduler configs, pool metrics, and reproduction tests.

### Stress-Testing Questions

- If the query runs faster while the scheduler still runs on every node, can this recur?
- If the pool grows from 30 to 60 while DB `max_connections` stays fixed, what breaks?
- If readiness returns 503 when the pool saturates, do peer nodes have spare capacity?
- If Tomcat restarts, does the job auto-trigger again and recreate the overload?
- If using a distributed lock whose lease expires mid-job, can two owners run concurrently?

5 Whys works when every step cites evidence. If a chain lands on “human error,” stop and ask how systems and guardrails made the mistake easy to make or hard to detect.

## 10. Fault Trees and Testing Competing Hypotheses

For “Tomcat stops serving HTTP,” multiple branches exist:

~~~mermaid
flowchart TD
    T["Backend stops serving requests"] --> P["Process/JVM not running"]
    T --> C["Connector not LISTENING/accepting"]
    T --> W["Context/WAR not ready"]
    T --> N["Network/proxy cannot reach backend"]
    P --> P1["Java path/VM flags/memory"]
    P --> P2["Catalina bootstrap/XML"]
    C --> C1["Port conflict/bind address"]
    C --> C2["TLS keystore/AJP/Executor"]
    W --> W1["Servlet API/classloader"]
    W --> W2["JNDI/DB/config/permissions"]
    N --> N1["Firewall/DNS/route"]
    N --> N2["LB health/Host/SNI"]
~~~

An RCA must not stop at the first branch matching symptoms. Build a **hypothesis table** with discriminating tests:

| Hypothesis | Supporting evidence | Contradicting evidence | Next check |
|---|---|---|---|
| JVM crash from OOM | Exit 137 / `OOMKilled`, cgroup event | Process stayed up, low memory during window | Check cgroup/GC logs and node events |
| Connector out of threads | Busy threads near max, queue growing | Connector has headroom, latency at proxy | Thread dumps, JMX/metrics, direct test |
| DB pool exhaustion | Active=max, pending rising, connection wait stacks | Pool has idle capacity and low acquire time | Trace DB spans, pool metrics, query stats |
| TLS handshake failure | SSL exceptions, handshake errors | Direct HTTP backend works, LB shows TLS errors | Check cert/SNI/trust/protocols |
| WAR Context failed | `Context startup failed`, app route 404 | Context ready and direct app route succeeds | Catalina/localhost logs, app bootstrap |
| LB routing error | Direct backend 200, LB 502 | Direct backend also fails simultaneously | Proxy logs, routes/health checks/ACLs |

### Picking Discriminating Checks

Good checks force competing hypotheses to predict **opposite outcomes**. For instance:

- If Tomcat's Connector is broken, direct node requests fail identically.
- If only the LB sent wrong Host/SNI, direct requests with right Host/SNI pass.
- If one app Context failed to deploy, a sibling WAR on the same Tomcat can still respond.
- If the JVM hit OOM, cgroups/exit codes/GC show it rather than just HTTP 503.

Never run destructive tests in production to prove hypotheses. Reproduction and fault injection belong in staging or an isolated node with strict blast-radius caps and rollback.

## 11. Reading Evidence Across Every Tomcat Layer

| Layer | Evidence sources | Questions the RCA can answer |
|---|---|---|
| OS / container | systemd journal, kernel OOM, cgroups, disk/inodes, SELinux/AppArmor | Was the process killed? Which permission/mount blocked it? |
| JVM | GC logs, JFR, heap/threads, exit codes, native memory | GC pauses, OOM, deadlocks, classloading? |
| Catalina lifecycle | Catalina/JULI logs, lifecycle events | How far did Server/Service/Host/Context start? |
| Connector / Executor | JMX/Micrometer, access logs, thread dumps | Were ports, threads, connections, or queues saturated? |
| Web application | App logs, Spring events, traces | Which Filter, Servlet, Bean, or route failed? |
| Session / security | Session Manager/store metrics, auth logs | Lost sessions, serialization bugs, login/CSRF errors? |
| JNDI / database | Pool metrics, DB logs/query plans, JDBC traces | Binding, auth, connection waits, locks? |
| Proxy / LB / network | Access logs, health checks, TLS/DNS/firewalls | Did traffic reach Tomcat or fail at the edge? |
| Release / config | Git diffs, artifact checksums, CI/CD audits | Which changes were live on affected nodes? |

### Understanding Tomcat Log Scopes

- `catalina.*.log` records JULI container/lifecycle events.
- `localhost.*.log` holds Host/Context/app lifecycle errors per logger config.
- Access logs show requests, statuses, and durations without full stack traces.
- Application logs hold business exceptions and dependency context.
- Reverse proxy logs show requests blocked before reaching Tomcat.

Reading only `catalina.out` while ignoring access logs hides which requests failed. Reading only access logs while ignoring app logs shows 500s without code paths.

## 12. Example RCA: Connector Out of Worker Threads Due to Slow Downstream

### Simulated Scenario

A Tomcat 11 instance serving `/api/orders` runs an HTTP NIO Connector and Executor capped at 200 worker threads. A downstream service slows down; each request blocks one worker on a synchronous HTTP client call. Arrival rate stays steady, busy workers hit 200, p99 climbs, and the LB begins timing out.

### Evidence

~~~text
tomcat.threads.busy       = 200
tomcat.threads.config.max = 200
http.server.requests p99 = 7.8 s
downstream.client p99    = 6.9 s
JVM CPU                  = 42%
GC pause p99             = 80 ms
HTTP 5xx                 = 11.5%
~~~

Assuming real metrics are properly wired, these numbers are illustrative. Thread dumps show most request threads inside HTTP client socket reads—pointing to **blocking downstream waits** rather than CPU saturation or GC pauses.

### Causal Analysis

~~~mermaid
flowchart TD
    D["Downstream API latency rises"] --> W["Tomcat request workers block waiting"]
    W --> B["Busy threads hit max"]
    B --> Q["New requests queue / time out"]
    Q --> E["HTTP 5xx and p99 climb"]
    R["HTTP client timeout > request deadline"] --> W
    C["No bulkhead / concurrency cap"] --> B
    M["Alerts watch CPU/GC only"] --> A["Slow detection"]
    A --> I["Longer impact window"]
    E --> I
~~~

### Root Cause and Contributing Factors

**Identifiable root cause:** synchronous request processing tied up Tomcat worker threads while awaiting downstream responses, without timeouts/deadlines or concurrency caps bounding total concurrent downstream waits. Once downstream latency exceeded the budget, the worker pool exhausted and Tomcat lost headroom for new traffic.

**Contributing factors:**

- HTTP client timeout exceeded caller request deadlines.
- No bulkhead or circuit breaker isolation.
- Alerts omitted busy/max threads and downstream latency.
- Load tests did not simulate downstream degradation.
- LB timeouts and app timeouts were uncoordinated.

### Corrective Actions

1. Align connect, read, and overall deadlines with the end-to-end request budget.
2. Cap downstream concurrency via bulkheads and connection pools.
3. Add circuit breakers and fallbacks where business semantics allow.
4. Evaluate async processing for suitable workloads without introducing unbounded queues.
5. Alert on busy threads, downstream latency, pool pending, and route p99.
6. Load-test under downstream latency/timeouts and verify N-1 capacity.

### Verification

- Under controlled downstream p99 spikes, busy threads remain bounded.
- Timed-out requests terminate cleanly within the budget.
- Circuit breakers/bulkheads trip and recover cleanly once downstream heals.
- HTTP p99 and 5xx remain inside SLO or fallback contract.
- No spike in business errors or retry storms.

Simply raising `maxThreads` does not qualify as a complete fix: it allows more concurrent requests to pile onto the degraded downstream and can worsen failures.

## 13. Example RCA: Session Loss After Rolling Deployment

### Symptom

After deploying WAR R2, a portion of users are logged out or see empty shopping carts. Tomcat health/readiness stays UP, Connectors work, and HTTP error rates stay low. Both R1 and R2 share an external session store.

### Simulated Evidence

- R1 stored session attribute `cart` as `com.example.CartV1`.
- R2 changed fields, package, or serializer while keeping the same `cart` key.
- Session deserialization errors spiked on R2, or R2 deserialized with new fields defaulting to `null`.
- R2 rollout coincided with a session namespace/serializer change.
- Affected users clustered around sessions created prior to rollout.

### Causal Graph

~~~mermaid
flowchart TD
    A["R2 alters serialized session contract"] --> B["R2 cannot read or misreads R1 state"]
    B --> C["Session attribute cart becomes null or invalidated"]
    C --> D["Users see empty carts / forced logouts"]
    E["Canary tests only create sessions on R2"] --> F["Misses R1->R2 incompatibility"]
    F --> A
    G["Rollback R1 cannot read R2 writes"] --> H["Risk climbs on blind binary rollback"]
~~~

### Root Cause

R2 changed the representation of an existing session attribute without backward-compatible deserialization or migration for R1-created sessions. Release gates lacked a **new code reads old session** test, and rollback readiness lacked an **old code reads new state** check.

### Corrective Actions

- Keep session DTOs/keys stable or introduce schema versioning and dual-read migration.
- Move business-critical state into an authoritative database so sessions store only IDs.
- Test bidirectional compatibility (R1→R2 and R2→R1) using fixtures generated by real release artifacts.
- Keep old readers intact through TTL, sliding expiration, and rollback windows.
- Monitor deserialization errors, forced re-logins, and cart integrity.

### Verification

1. Generate session fixtures using R1.
2. Deploy R2 canary to read/write fixtures and assert business invariants.
3. Verify R1 can read R2-written state if rollback is supported.
4. Test node failover and session expiration.
5. Verify user/cart/auth correctness, not merely HTTP 200.

Never blame “the session store failed” without proving byte/key/TTL/availability issues. The store can be perfectly healthy while app schema incompatibility destroys sessions.

## 14. Example RCA: HTTPS Connector Fails to Start After Certificate Rotation

### Symptom

After rotating a TLS certificate, HTTP Connector 8080 listens normally while HTTPS 8443 does not; the LB marks backends unhealthy and HTTPS users see 502/503. Catalina logs record a Connector `LifecycleException` whose nested cause is `AccessDeniedException` opening the keystore.

### Evidence to Capture

- Before/after hashes or revisions of the secret/keystore, without putting private keys in reports.
- Service UID/GID and permissions on the file plus every parent directory.
- Mount paths on the actual host/container, not merely paths in deployment manifests.
- SELinux/AppArmor audit denials and volume mount modes.
- Connector startup logs, port `LISTEN` states, and post-fix TLS handshakes.
- Secret rotation and rollout change records.

### Verifiable Root Cause

Secret rotation wrote the updated keystore under a mount path or ownership incompatible with Tomcat's service identity. The non-root process could not read the file, failing TLS Connector initialization. This is a **permissions/mount contract failure in the rotation workflow**, not a certificate-chain bug unless chain evidence shows otherwise.

### Contributing Factors

- Pipeline checked secret existence rather than testing readability under Tomcat's UID.
- Health checks tested HTTP 8080 only, missing HTTPS 8443.
- Lifecycle policy let the process remain alive after one Connector failed, making process-level dashboards look green.

### Remediation and Verification

1. Fix mounts, ACLs, and ownership for the exact service identity without making private keys world-readable.
2. Add a preflight check verifying file readability inside the real container `securityContext`.
3. Canary one instance; confirm Connector 8443 is in `LISTEN` and verify TLS handshakes with CA/SNI/hostname checks.
4. Add readiness/monitoring specifically for the HTTPS listener and alert on missing Connectors.
5. Rehearse the next secret rotation in staging, including rollback and expiration.

## 15. Example RCA: Context Fails After JDK or Dependency Change

### Symptom

Tomcat keeps running and sibling apps work, yet Context `/legacy` fails to deploy after updating its WAR. Logs show `UnsupportedClassVersionError` or `NoClassDefFoundError` inside a listener.

### Analysis

Never conclude “Tomcat is incompatible with Java” from a single class error. Determine:

- Which class failed, and whether it sits in the WAR or Tomcat shared libraries?
- Which Java target compiled the WAR?
- Which JDK actually runs the Tomcat service?
- Does the app use `javax.servlet` or `jakarta.servlet`?
- Are `provided` scopes clean, or are duplicate API JARs packaged?
- Did one Context fail or all Contexts?

### Sample Root Cause

A WAR dependency was compiled for Java 21 while the Tomcat service runs Java 17. The context listener loaded that class during startup and the JVM threw `UnsupportedClassVersionError`. Tomcat runtime stayed healthy; only that application Context failed.

### Corrective Actions

- Build artifacts targeting the runtime's supported Java version, or upgrade the JDK per the compatibility matrix.
- Add a CI gate verifying class-file bytecode targets and dependency compatibility.
- Test WAR deployment on the exact target Tomcat/JDK image prior to production.
- Add per-Context readiness and deployment-failure alerts rather than relying on process liveness.
- Retain known-good artifacts and rollback procedures after verifying DB/session compatibility.

## 16. Example RCA: Full Disk / Inodes Causing Cascading Tomcat and App Errors

### Symptom

A Tomcat instance starts logging `No space left on device`, access logs freeze, JSP compilation fails, and uploads return 500. The process has not exited yet readiness flaps.

### Look Beyond `df -h`

| Possibility | Clue |
|---|---|
| Disk blocks full | `df -h` near 100% |
| Inodes exhausted | `df -i` at 100% despite free bytes |
| Deleted-open file descriptors | Files unlinked yet `lsof +L1` shows process still holding space |
| Quota reached | Filesystem has space, user/project quota hit |
| Read-only remount | Kernel/filesystem logs report read-only |
| Broken rotation / collector | Log files grow, rotation stops, or agent stops reading |

### Sample Causal Graph

~~~mermaid
flowchart TD
    A["Debug log level enabled too broadly"] --> B["Log volume multiplies"]
    B --> C["Disk / inodes fill up"]
    C --> D["JULI/access logs and temp/work cannot write"]
    D --> E["JSP/upload/request errors"]
    E --> F["Readiness fails, LB drops backend"]
    G["No disk/inode alerts"] --> H["Late detection"]
    H --> F
~~~

### Remediation and Verification

- Identify directory/file owners, space, inodes, quotas, and deleted-open descriptors.
- Restore rotation/retention per owner; never delete open files or legal-hold logs blindly.
- Return logger verbosity to approved baselines while keeping error/audit events intact.
- Configure quotas, rotation, and buffering across Tomcat logs, container runtimes, and collectors.
- Alert on disk/inode usage and growth rates; verify end-to-end log ingestion.
- Load-test expected log volume and simulate collector outages.

Never blame a “Tomcat memory leak” simply because requests started failing at the same time disk filled up; verify each resource separately.

## 17. Example RCA: Tomcat Restart Loops from Bad Liveness Probes

### Symptom

During rollouts, Kubernetes keeps restarting Pods; cold startup takes 70 seconds, capacity drops, and 503s climb. `kubectl describe pod` shows `Liveness probe failed` before startup finishes.

### Evidence

- Startup p95/p99 duration and application ready events.
- `startupProbe`/`livenessProbe` paths, periods, timeouts, and `failureThreshold`.
- Pod events, restart counts, and container exit reasons.
- Logs showing JVM/Tomcat still bootstrapping when kubelet killed the container.
- Context path and management port of the WAR or embedded app.

### Sample Root Cause

The liveness probe hit an unsuitable endpoint without a sufficient startup budget. Legitimate cold starts exceeded the probe's budget, causing kubelet to restart the process before the Context became ready and locking Pods into a restart loop.

### Corrective Actions

- Use `startupProbe` sized to measured cold-start budgets.
- Separate `liveness` from readiness and external dependency checks.
- Configure the exact main port and context path; never return fake 200s to pass probes.
- Verify termination grace, rollout surge, and N-1 capacity.
- Test cold starts under CPU/memory pressure and slow dependencies.

### Verification

- Cold-start p99 stays within `startupProbe` budget with headroom.
- Zero restarts occur during valid bootstraps.
- Liveness still fails during controlled unrecoverable hang tests.
- Readiness flips true only once the Context can genuinely serve requests.

## 18. Concluding Root Causes at the Mechanism Level, Not Labels

Common vague conclusions to avoid:

| Weak statement | Flaw | Verifiable alternative |
|---|---|---|
| “Tomcat hung” | Names neither component nor failure mode | “HTTP NIO Executor reached 200/200 busy threads; thread dumps showed 86% of workers blocked on synchronous downstream socket reads.” |
| “Database error” | Unclear whether DB or caller failed | “Connection acquire p99 exceeded 5 s; pool held 30/30 active while query X averaged 8 s under workload Y.” |
| “Caused by deploy” | Temporal correlation is not causation | “R2 altered serializer key/type; R1 fixtures failed deserialization on R2; failures impacted only pre-release sessions.” |
| “Missing monitoring” | Identifies no concrete control gap | “No alerts monitored connector busy/max or pool pending; the first alert fired only after 10 minutes of 5xx breach.” |
| “Permission error” | Names no identity, path, or policy | “Tomcat UID 10001 lacked traverse rights on `/etc/tomcat/tls`; audit logs recorded AVC denials on keystore read.” |
| “Human error” | Assigns blame without explaining missing guardrails | “Change pipeline allowed secret rotation without a service-UID readability/handshake preflight.” |

### Four Properties of a Strong Root Cause

1. **Specific:** names components, conditions, and mechanism.
2. **Evidence-backed:** supported by logs, metrics, configs, or tests.
3. **Actionable:** points to concrete changes that alter the mechanism.
4. **Falsifiable:** testable checks exist that would disprove the conclusion if predictions failed.

If any of the four is missing, document the uncertainty and remaining checks instead of overclaiming.

## 19. Designing Corrective Actions: Fix Mechanisms, Not Just Incidents

Each action should trace straight back to a root cause or contributing factor, specifying **owner, deadline, deliverable, acceptance criteria, and verification method**.

| Field | Question | Example |
|---|---|---|
| Action | What specific change will happen? | Add query timeout and cluster concurrency cap to export job |
| Rationale | Which mechanism does it address? | Limits connection hold time and concurrent export jobs |
| Owner | Who owns delivery? | Export service engineering team |
| Due date | When is it due? | Date tracked in issue tracker |
| Priority | Urgency? | P0/P1/P2 per internal risk matrix |
| Acceptance criteria | Quantitative pass check? | Pool pending stays below threshold under target load test |
| Verification | Who/what confirms? | Load test report + post-rollout dashboard |
| Rollback | What if the change degrades things? | Feature flag / config or version rollback |

### Rewriting Weak Actions into Verifiable Actions

| Weak | Why it fails | Verifiable action |
|---|---|---|
| “Improve monitoring” | No metric, threshold, or owner | “Expose Hikari pending/acquire-time and Tomcat busy/max; alert above threshold for 5 min with runbook checking DB waits.” |
| “Tune Tomcat” | Unclear component or target | “Load-test 2× peak RPS with 1 s downstream latency; confirm p99 meets SLO and busy workers keep headroom.” |
| “Tell devs to be careful” | Adds zero guardrails | “Run `configtest` in CI, deploy WAR to target Tomcat/JDK image, and assert readiness prior to promotion.” |
| “Prevent bad deploys” | No concrete release gate | “Canary synthetic R1→R2 and rollback R2→R1 session checks must pass before traffic ramp.” |
| “Fix file permissions” | No UID, path, or mode specified | “Run preflight as UID 10001 verifying keystore readable and logs/work writable; ensure private keys are not world-readable.” |
| “Watch logs” | No retention or collector SLA | “Alert when oldest log event age exceeds 2 min or dropped records > 0; test exporter outage and backfill.” |

### Classifying Actions by Defense Layer

1. **Prevention:** block the trigger or fault condition (timeouts, schema compatibility, config validation).
2. **Containment:** shrink blast radius (bulkheads, per-context isolation, canaries, rate limits).
3. **Detection:** catch early before major user impact (metrics, SLO alerts, synthetic probes).
4. **Recovery:** speed restoration (known-good artifacts, automated rollback, runbooks).
5. **Learning:** strengthen tests, docs, ownership, and change processes.

Not every incident needs all five layers. Pick high-leverage, achievable actions rather than generating 30 vague tasks nobody finishes.

## 20. Prioritizing by Risk and Blast Radius

Order actions by:

- User/business severity if the failure recurs.
- Probability of recurrence and whether triggers still exist.
- Blast radius across nodes, Contexts, and tenants.
- Current detection speed and recovery time.
- Cost and risk of the corrective change itself.

### Example Priority Matrix

| Priority | Characteristics | Example |
|---|---|---|
| **P0 — Immediate risk** | Active security/data-loss exposure or ongoing outage | Exposed private key; unmitigated data corruption |
| **P1 — High** | High recurrence likelihood, large impact, or missing critical guardrail | No rollback-safe session schema during rollouts |
| **P2 — Medium** | Shrinks detection/recovery time or reduces moderate failure risk | Missing Tomcat busy-thread / pool-pending alerts |
| **P3 — Improvement** | Maintainability or diagnostic polish with no immediate risk | Standardizing dashboard/log field names |

P0–P3 definitions are illustrative; use your organization's taxonomy. Never downgrade a security or data-integrity fix simply because the outage itself ended.

### Choosing Combined Actions Over Single-Knob Tweaks

Example for connection pool exhaustion:

- Raising pool size alone pushes load onto the database.
- Raising Tomcat `maxThreads` alone queues more threads against DB waits.
- Periodic restarts hide symptoms while inducing cold-start spikes.
- **Query optimization + timeouts + concurrency/bulkhead caps + DB-aligned pool sizing + alerts/verification** addresses multiple layers safely.

Always model end-to-end capacity: 8 Tomcat instances × pool 30 = 240 potential connections against a database budget of 150 connections. Account for peer clients, failover surges, migration jobs, and reserved admin slots—never size for one node in isolation.

## 21. Verifying Fixes: From Unit Tests to Production Observation

A corrective action is complete only when **evidence proves it prevents or mitigates the failure mechanism under relevant conditions**.

| Verification tier | Purpose | Tomcat example |
|---|---|---|
| Static / config validation | Catch misconfigurations before runtime | XML parse/`configtest`, secret/permission preflights |
| Unit tests | Validate new logic | Timeout policy, schema migration converters |
| Integration tests | Validate integrated components | WAR deploy, JNDI datasource, TLS connector |
| Failure injection | Exercise fault conditions safely | Slow DB, downstream resets, disk quotas |
| Load / stress tests | Confirm behavior under load | Busy threads, pool waits, p99, N-1 capacity |
| Canary / rolling | Validate on live traffic with bounded blast radius | R1/R2 session compatibility, health checks |
| Production monitoring | Confirm post-rollout health | SLOs, error rates, GC, sessions, alerts |
| Regression gate | Prevent the bug from returning | CI checks, release gates, policy rules |

### Quantitative Pass Criteria

Avoid writing `verify: Tomcat runs fine`. Instead specify:

- Every required Connector enters `LISTEN` on expected address/port within budget.
- WAR Context boots cleanly; readiness returns 200 only after required dependencies are ready.
- Load tests at target RPS/concurrency/downstream latency meet p95/p99/5xx SLOs.
- Busy threads and DB pool pending maintain headroom with bounded queues.
- Session fixtures across R1→R2 and R2→R1 preserve all business invariants.
- TLS handshakes validate chain, SAN, SNI, expiry, and protocols.
- Log collectors drop zero records across recovery-budget outage windows.
- Disk/inode growth stays under forecast with rotation working.

### Match Verification to the Failure Mode

| Root cause | Right verification |
|---|---|
| Bad JVM flag | Boot with the service's actual JDK and flags |
| Invalid `server.xml` | `configtest` + live startup + Connector checks |
| Port collision | Test binding inside target network namespace and inspect socket owners |
| TLS keystore permissions | Test readability and handshakes under the actual service UID/container identity |
| WAR namespace mismatch | Deploy artifact onto target Tomcat/JDK and smoke-test the Context |
| DB pool exhaustion | Load-test with production-like queries, latency, and concurrency |
| Session incompatibility | Bidirectional serialization/store compatibility tests |
| Disk / inodes full | Controlled growth/rotation/quota tests and collector lag checks |
| Liveness restart loop | Cold-start tests plus startup/readiness/liveness fault injection |

Re-running a single request after restart **does not verify** capacity, failover, concurrency, or security policy.

## 22. Designing Regression Tests and Release Gates

RCAs pay lasting dividends when findings turn into **automated checks** at the right gate:

| Failure category | CI/CD gate |
|---|---|
| Java version mismatch | JDK/Tomcat matrix and class-file target checks |
| Obsolete JVM options | Startup smoke test on exact JDK/container image |
| XML/config errors | `catalina.sh configtest` in an equivalent environment |
| Connector bind / TLS | Port bind, keystore readability, and TLS handshake integration tests |
| WAR Context failure | Deploy artifact into target Tomcat and hit health/smoke endpoints |
| JNDI / JDBC failure | Integration tests for resource binding, drivers, and connectivity |
| Permission failure | Run container under non-root UID with read-only root filesystem matching production |
| Session schema mismatch | Cross-version fixture tests R1→R2 and rollback R2→R1 |
| Logging pipeline drops/duplicates | End-to-end synthetic events, parser checks, collector outage/restart tests |
| Liveness false positives | Cold-start tests and failure injection |

### Place Release Gates at the Right Layer

- **Build gate:** dependency compatibility, Java target, unit tests.
- **Image gate:** image scan, non-root UID, paths/permissions, startup.
- **Deploy gate:** config validation, TLS, Connectors, Context, readiness.
- **Canary gate:** SLO/metrics, session/auth/business correctness.
- **Promotion gate:** N-1 capacity, rollback compatibility, logs/traces.

Never cram heavy validation into liveness endpoints. CI/deployment pipelines belong to heavy verification; runtime readiness should reflect only traffic-serving readiness.

### Avoid Sham Regression Tests

Serializing and deserializing using the same R2 class **does not test** R1/R2 compatibility. You need real fixtures/artifacts produced by actual old and new releases using production's serializer/config. Similarly, XML linting does not prove keystore readability, and testing file access as root does not prove the service UID can read it.

## 23. Verifying Effectiveness After Action Deployment

Verify across three tiers:

1. **Technical acceptance:** the action shipped properly and tests pass.
2. **Operational acceptance:** metrics, alerts, and runbooks reflect the change and on-call knows how to use them.
3. **Outcome validation:** over a representative observation window, the failure mode stays gone and SLOs hold.

### Choosing the Observation Window

Do not pick “24 hours” by habit. The window must span:

- Peak traffic and daily/weekly traffic patterns.
- Scheduled jobs, batch exports, backups, and certificate rotations if relevant.
- Rolling deployments/restarts and session TTLs if relevant.
- Reproducible failover and scale-in/out conditions.
- Enough time for counters and alerts to gather valid samples.

If an incident triggers every Monday during batch runs, observing 30 minutes post-deploy proves nothing. Specify **observe through the next scheduled batch** or run equivalent load/failure tests in staging.

### Action Closure Criteria

| Status | Criteria |
|---|---|
| Open | Not yet implemented or missing owner/deadline |
| In progress | Implementation, config, or rollout underway |
| Implemented | Shipped to staging/production per scope |
| Verified | Acceptance tests and evidence passed |
| Monitoring | Undergoing outcome observation window |
| Closed | Owner/reviewer signed off on evidence with zero blockers |
| Deferred / Accepted risk | Documented rationale, owner approval, review date, and compensating controls |

“Merged” or “deployed” does not equal “verified.” Actions blocked on external dependencies should list both the blocker and responsible owner.

## 24. Defining SLIs, SLOs, and Guardrails Post-RCA

Connect technical mechanisms to service objectives:

- **SLI (Service Level Indicator):** quantitative measure of service quality, e.g. ratio of successful checkout requests.
- **SLO (Service Level Objective):** internal target for an SLI over a rolling window.
- **Error budget:** allowable unreliability under the SLO.
- **Guardrail:** technical or business rule governing safe releases, scaling, or routing.

### Example SLIs for a Tomcat Service

| SLI | Example definition | Notes |
|---|---|---|
| Availability | Successful eligible requests / total eligible requests | Define eligibility and probe exclusions clearly |
| Latency | Request duration p95/p99 | Scoped by route/operation with proper histograms |
| Correctness | Invariant-valid transactions / accepted transactions | Goes beyond HTTP 2xx |
| Session continuity | Valid sessions preserved across rollout/failover | Separate unintended loss from re-auth policy |
| Deployment health | Ready replicas / desired replicas | Does not prove business correctness |
| Log delivery | Events ingested / events emitted per contract | May require event IDs / synthetic probes |

Hypothetical SLO: 99.9% eligible checkout requests succeed over rolling 30 days, p99 under 1 second during normal peak hours. This is **not a universal recommendation**; service owners, product, and SRE must agree on targets grounded in user expectations and system capacity.

### Guardrails Reflecting RCA Mechanisms

When RCA reveals connector saturation:

- Block release promotion if peak + failure load tests breach busy-thread headroom.
- Alert when busy threads/max stay high **alongside** rising p99.
- Enforce downstream timeouts, concurrency caps, and N-1 capacity.

When RCA reveals session incompatibility:

- Release gates require new code to read old-session fixtures.
- Rollback gates verify old code reads new state or execute a documented transition plan.
- Never retire legacy schemas before session TTL and rollback windows expire.

When RCA reveals TLS rotation failures:

- Monitor cert expiry and run service-UID rotation preflights.
- Health-check the exact HTTPS listener, SNI, and chain.
- Canary rotations with rollback readiness.

## 25. Auditing Monitoring Quality and Detection Gaps

Monitoring creates value only when signals drive **the right decision at the right time**. A dashboard with 100 charts does not automatically lower MTTR.

### Evaluation Questions

1. When did the first SLI begin drifting?
2. When did the first alert fire, and how far behind impact onset was it?
3. Did the alert reach the right on-call team with a usable runbook?
4. Did alerts distinguish symptoms from likely causes?
5. Do noisy false-positive alerts cause alert fatigue?
6. Were critical metrics, traces, or logs missing or lost to sampling/rotation?
7. Do readiness/liveness probes reflect actual failure modes?
8. Could a single failing node hide behind cluster-wide averages?
9. Do log collectors and Prometheus themselves have independent monitoring?
10. Were newly added signals tested via failure injection post-implementation?

### Quantifying a Detection Gap

~~~text
Impact begins             09:08 UTC
First SLI breach          09:09 UTC
First alert fires         09:18 UTC
On-call acknowledges     09:21 UTC
Mitigation starts         09:25 UTC
Service stable            09:34 UTC
~~~

Here, detection lag from SLI breach to alert was 9 minutes; acknowledgement added 3 minutes; mitigation started 4 minutes later. Never blame on-call speed when paging policies, alert routing, runbooks, or missing telemetry caused the lag. Analyze **time to detect, time to acknowledge, time to mitigate, and time to recover** separately.

### Signals Never to Trust Alone

- Low CPU does not prove Tomcat has thread headroom.
- Low heap does not prove the process avoided native/cgroup OOM.
- Process alive does not prove the Context is ready.
- `/actuator/health=UP` does not prove every Connector/TLS endpoint works.
- HTTP 200 does not prove business transactions succeeded.
- Absence of `ERROR` logs does not prove zero errors if log pipelines dropped events.
- A counter dropping after restart does not mean traffic dropped.

RCAs should document **which signals existed, which were missing, and which decisions suffered**—not merely list generic metrics to add.

## 26. Blameless Reviews and Participant Interviews

Effective RCAs uncover facts and system dynamics rather than hunting for individuals to blame. During incidents, people make decisions with incomplete visibility, time pressure, and existing guardrails.

### Framing Questions

| Blaming question | System-focused question |
|---|---|
| “Who deployed the broken build?” | “Which change shipped, and which release gate allowed it through?” |
| “Why didn't you restart earlier?” | “What signals did on-call see, and what did the runbook recommend?” |
| “Who forgot the alert?” | “How are metric/alert ownership and reviews defined?” |
| “Why wasn't this tested?” | “Where did staging differ from production in JDK, data, load, topology, or permissions?” |
| “Why did you bump `maxThreads`?” | “What hypothesis drove that change, what evidence existed then, and how were trade-offs assessed?” |

### Interview Practices

- Hold brief individual interviews to capture timelines and decision points.
- Ask what responders knew **at that exact moment**, avoiding hindsight bias.
- Collect links to alerts, dashboards, command outputs, changes, and runbooks.
- Separate direct observations from personal inferences.
- Let interviewees review quoted excerpts before publishing.
- Never collect unnecessary credentials or PII.

Blameless never means zero accountability. **Clear ownership, change approvals, and action follow-through remain essential**; the goal is simply avoiding turning systemic flaws into personal moral judgments.

## 27. Running an Effective Post-Incident Review

A good review aligns teams on mechanism, confidence, and follow-up actions:

### Pre-Meeting Preparation

1. Share draft executive summary, timeline, impact metrics, and causal graph beforehand.
2. Link raw evidence sources so reviewers can verify facts.
3. Explicitly label facts, inferences, unknowns, and competing hypotheses.
4. Draft corrective actions with proposed owners, dependencies, and acceptance criteria.
5. Share within authorized access boundaries with secrets/PII redacted.

### Example 45–60 Minute Agenda

| Duration | Topic | Target outcome |
|---|---|---|
| 5 min | Impact and executive summary | Shared understanding of scope |
| 10 min | Timeline and detection/response | Consensus on milestones |
| 15 min | Technical causal analysis | Confirm or refine root cause |
| 10 min | Contributing factors and control gaps | Pick high-leverage improvements |
| 10 min | Actions, owners, acceptance criteria | Concrete commitments |
| 5 min | Unknowns and follow-ups | Explicitly track open questions |

Do not use review meetings to debug an incident live from scratch without prep. When root cause remains disputed, record competing hypotheses and assign verification tests rather than forcing consensus just to wrap up on time.

### Right Attendees

- Incident commander / on-call responder.
- Tomcat / platform owner.
- Application / service owner.
- Database, network, security, or SRE depending on failure domain.
- Release/change owner if deploy-related.
- Product/support when user/business impact needs clarification.

Avoid broadcasting sensitive details company-wide unnecessarily; tailor summaries to each audience.

## 28. Copyable RCA Report Template

This template is a **structural skeleton**, not a real incident report. Replace placeholders strictly with verified facts; never insert guesses.

~~~markdown
# Root Cause Analysis: [Incident Title]

## 1. Metadata
- Incident ID:
- Service / Tomcat instance / environment:
- Severity:
- Incident owner:
- RCA reviewer:
- Incident window (UTC):
- Impact window (UTC):
- Release / image digest / JDK / Tomcat:
- Change references:

## 2. Executive summary
[What happened, user impact, current status, and verified root cause.]

## 3. Customer and business impact
- Users / tenants affected:
- Requests / transactions affected:
- Availability / latency / correctness:
- Data loss or duplication:
- Security/privacy impact:
- SLO/error budget impact:

## 4. Detection and response
- First signal / alert:
- Acknowledgement:
- Mitigation start:
- Recovery complete:
- What worked:
- What delayed detection or mitigation:

## 5. Timeline (UTC)
| Time | Event | Evidence/source | Confidence |
|---|---|---|---|
| | | | |

## 6. Technical analysis
- Symptom:
- Failure mode:
- Trigger:
- Root cause mechanism:
- Contributing factors:
- Detection/recovery gaps:
- Competing hypotheses and how they were tested:

## 7. Evidence
- Tomcat/JULI/application/access logs:
- JVM/GC/JFR/thread dumps:
- Connector/Executor/JMX metrics:
- DB/dependency traces:
- LB/network/container events:
- Release/config hashes:
- Evidence location and access controls:

## 8. Recovery and resolution
- Immediate mitigation:
- Permanent fix:
- Rollback/roll-forward decision:
- Verification performed:

## 9. Corrective action tracker
| Action | Category | Owner | Due | Priority | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| | Prevention/Detection/Recovery | | | | | |

## 10. Verification and observation
- Tests/failure injection:
- Load/canary results:
- Production observation window:
- SLO/SLI evidence:
- Remaining risks:

## 11. Lessons learned
- What worked:
- What should change:
- Unknowns:
- Follow-up review date:
~~~

### Rules for Using the Template

- Record `Unknown` or `Not measured` whenever evidence is missing; never leave fields blank where they look like zero.
- Label a root cause **confirmed** only with sufficient mechanism and evidence; otherwise mark it provisional/likely.
- Track all actions in an owned issue tracker with due dates, not solely inside Markdown.
- Link to redacted, access-controlled evidence.
- Keep sensitive details out of free-text fields unless necessary.

## 29. Completed Abbreviated RCA Example

Simulated pool-exhaustion example showing how evidence links to actions:

### Executive Summary

On November 28, the checkout service breached SLOs for p99 latency and 5xx errors for 26 minutes. Three of eight Tomcat instances were affected. Thread dumps and Hikari metrics showed request workers waiting on DB connections while an export job ran concurrently across multiple nodes, inflating connection hold times. Halting the job and draining nodes restored service. The verified root cause was **unbounded cluster-wide job concurrency combined with long connection-holding queries**, alongside missing capacity protections and alerts.

### Impact

- 120,000 logical requests during the impact window.
- 16,800 requests failed/timed out per SLI: 14% error rate.
- Checkout p99 rose from 350 ms to 8.2 s.
- No confirmed lost orders; business reconciliation found zero duplicates in the sampled window. Real reports must state exact reconciliation scope and confidence.

### Timeline (UTC)

| Time | Event | Source |
|---|---|---|
| 09:03 | Export job starts across multiple nodes | Scheduler logs |
| 09:08 | DB pool active hits max, pending rises | Hikari metrics |
| 09:09 | p99 crosses SLO | Prometheus |
| 09:10 | Checkout alert fires | Alert manager |
| 09:12 | On-call drains one node, stops export | Change/audit logs |
| 09:16 | Pool pending and latency drop | Metrics |
| 09:34 | Error rate returns to baseline | SLI dashboard |

### Root Cause and Contributing Factors

**Root cause:** scheduled export jobs lacked cluster-wide concurrency limits, and queries held connections beyond the request workload budget. Concurrent runs exhausted DB pools on multiple instances and blocked request workers waiting for connections.

**Contributing factors:** load tests omitted concurrent batch runs; alerts omitted pool pending/acquire-time; readiness ignored pool saturation; runbooks lacked DB pool and scheduled-job checks.

### Actions and Verification

| Action | Owner | Acceptance criteria |
|---|---|---|
| Enforce single cluster export owner and concurrency cap | Batch service team | Tested across 8 nodes with zero duplicate runs; lease/failover verified |
| Optimize query and enforce timeouts | Database / app teams | Query p95/p99 meets budget on representative dataset |
| Add DB pool wait/pending and Tomcat busy alerts | SRE | Fault injection triggers alerts before SLO burn exceeds threshold |
| Add batch workload to load tests | Performance team | Peak RPS + export concurrency meets p99/SLO |

**Illustrative caveat:** treat zero actions as verified until test and production observation evidence exists. Never cite this sample report as proof any real fix shipped.

## 30. Common Mistakes When Writing RCAs

| Anti-pattern | Why it weakens the report | How to improve |
|---|---|---|
| Starting from a single log line | One line may be a symptom or downstream effect | Combine logs, metrics, traces, configs, and timelines |
| Picking the latest deploy as root cause | Temporal correlation does not prove causality | Compare control groups, reproduction, and rollback behavior |
| Describing only how you restarted | Documents recovery while ignoring recurrence mechanisms | Identify the failure mode and underlying conditions |
| Using 5 Whys to blame a person | Assigns blame and misses systemic controls | Examine design, guardrails, visibility, and workloads |
| Dumping everything in the system | Obscures causal relevance during review | Keep causal evidence central; move extras to appendices |
| Omitting business impact | Hides real customer severity | Quantify logical requests/transactions and reconciliation |
| Writing “no data lost” unchecked | Creates false integrity claims | Write “unverified” until checked against authoritative stores |
| Recommending immediate thread/pool bumps | Often shifts bottlenecks and worsens overload | Model end-to-end capacity, timeouts, and backpressure |
| Actions without owners/deadlines | Guarantees follow-ups stall | Track every action with an owner and acceptance criteria |
| Calling deployed actions verified | Lacks outcome proof | Run tests, canaries, and observation windows |
| Hiding uncertainty | Readers mistake hypotheses for facts | State confidence levels and open questions |
| Leaving evidence unredacted | Leaks secrets/PII or corrupts forensics | Redact, restrict access, hash, and enforce retention |
| Closing RCAs before action review | Report drives zero systemic change | Track actions through Verified and Closed |

### Confidence Taxonomy

A simple taxonomy works well:

- **Confirmed:** direct evidence plus matching tests/observations prove the mechanism.
- **High confidence:** multiple independent sources agree, with minor unobserved details.
- **Likely:** explains most observations yet lacks a final discriminating test.
- **Possible:** fits part of the symptoms while competing hypotheses remain.
- **Unknown:** insufficient evidence.

These are descriptive labels, not statistical probabilities. Use your organization's confidence scale if one exists. Recording **unknown** is far better engineering than fabricating an answer.

### When an RCA Should Be Reopened

Reopen the review if:

- A new incident exhibits the same failure mode unexplained by the prior root cause.
- New evidence disproves earlier hypotheses.
- A corrective action fails acceptance or gets rolled back.
- Metrics show the failure condition persists despite “verified” actions.
- Architectural changes invalidate the previous RCA's assumptions.

An RCA captures evidence-based conclusions at review time, not immutable dogma.

## 31. Completion Checklist for a Tomcat RCA

### Scope and Impact

- [ ] Includes incident ID, service, environment, node/Pod/Context, and severity.
- [ ] Defines incident window and impact window in UTC.
- [ ] Quantifies impacted user/business operations and counts.
- [ ] Separates logical requests from backend retries/attempts.
- [ ] Checks data loss, duplicate transactions, session state, and security/privacy impact.
- [ ] Records SLI/SLO/error budget impact rather than just restart counts.

### Evidence and Timeline

- [ ] Multi-source timeline: LB, Tomcat, app, JVM, DB, OS/container, CI/CD.
- [ ] Timestamps, timezones, and clock skew assessed.
- [ ] Release/image digests, JDK/Tomcat versions, and config revisions captured.
- [ ] Relevant Catalina/JULI, application/access logs, and proxy logs preserved.
- [ ] Relevant Connector/Executor, JVM/GC, DB pool, and business metrics saved.
- [ ] Thread dumps/JFR/heap dumps collected only when justified and stored securely.
- [ ] Raw evidence retained per policy; shared copies properly redacted.
- [ ] Hashes and chain of custody documented when forensic integrity is needed.

### Causal Analysis

- [ ] Separates symptom, failure mode, trigger, root cause, and contributing factors.
- [ ] Includes a reviewable causal graph or fault tree.
- [ ] Competing hypotheses tested and exclusion reasons documented.
- [ ] 5 Whys / fault trees rest on evidence rather than blame.
- [ ] Evaluates OS/JVM/Catalina/Connector/Context/session/JNDI/DB/LB layers as relevant.
- [ ] Root cause describes a specific, actionable, and falsifiable mechanism.
- [ ] Confidence levels and unknowns explicitly noted.

### Resolution and Corrective Actions

- [ ] Immediate mitigation separated from permanent fixes.
- [ ] Rollback/roll-forward assessed alongside DB/session compatibility.
- [ ] Every action has owner, due date, priority, and rationale.
- [ ] Acceptance criteria are quantitative and matched to the failure mode.
- [ ] Each action has its own rollback plan.
- [ ] Covers prevention, containment, detection, and recovery controls where needed.
- [ ] Actions entered into a tracked system with active follow-up.

### Verification and Learning

- [ ] Unit, integration, and config tests added where appropriate.
- [ ] Failure injection, load, and canary tests run where needed.
- [ ] Readiness, Connectors, Context, TLS, JNDI, sessions, and business invariants verified.
- [ ] Production observation window spans representative load and triggers.
- [ ] Dashboards, alerts, and runbooks updated and tested.
- [ ] Actions marked Verified only after passing evidence.
- [ ] Post-incident review included right owners/stakeholders in a blameless format.
- [ ] Unknowns and deferred risks carry owners, review dates, and compensating controls.
- [ ] Report redacted and shared strictly within authorized access controls.

## 32. Self-Check Questions

**1. Tomcat restarted and HTTP 200 returned—does that mean the RCA is done?**

No. That only confirms recovery at test time. You still must identify the failure mechanism, impact, contributing factors, and verify corrective actions under relevant conditions.

**2. A deploy finished 2 minutes before errors started. Can we conclude the deploy is the root cause?**

Not yet. You must identify the specific change, failure mechanism, affected version scope, and check whether tests or rollbacks behave as predicted. Timestamps prove sequence, not causation.

**3. Tomcat busy threads hit max and the DB pool is full. What next?**

Cross-check thread dumps/traces with connection acquire/wait metrics, query plans, and scheduled jobs. Confirm whether request threads wait on DB or elsewhere, and inspect concurrent load vs. DB capacity.

**4. Can an RCA have multiple root causes?**

Yes. For example, a long connection-holding query plus an unbounded concurrent scheduler may both be required to trigger pool exhaustion. Causal graphs capture interacting branches clearly.

**5. Why shouldn't “developer forgot to test” be listed as a root cause?**

It describes no systemic condition that let the faulty change ship. Identify which release gate was missing, how staging diverged from production, and which concrete test catches that failure mode.

**6. How do you verify a session-compatibility fix?**

Generate real fixtures from R1 and R2 artifacts; verify R2 reads R1 state, and R1 reads R2 state if rollback is supported; assert user/cart/auth/business invariants rather than just deserialization or HTTP 200.

**7. Why can raising Tomcat `maxThreads` make an outage worse?**

When workers block waiting on DB or downstream calls, adding threads raises concurrency and queues more requests against the degraded dependency, exceeding backend capacity. Use timeouts, bulkheads/backpressure, and end-to-end capacity sizing instead.

**8. When should an action be marked Verified?**

After implementation ships, acceptance tests pass, and evidence confirms success in the target environment. While awaiting batch, peak, or failover observation, keep it in `Monitoring` until sufficient data arrives.

**9. How should you report when the root cause remains unknown?**

Document active hypotheses, supporting/contradicting evidence, current confidence, and the assigned next check with an owner. Never force a tidy conclusion just to close the report.

**10. Does a blameless RCA remove accountability?**

No. Every corrective action still requires an owner, deadline, acceptance criteria, and review. Blameless simply avoids blaming individuals in place of fixing mechanisms and guardrails.

## Conclusion

A valuable RCA for Tomcat operations explains **what happened, who/what was impacted, which mechanism caused failure, what evidence proves it, and how fixes were verified**. Simply noting that a restart, redeploy, or scale-out restored service does not prevent future outages. Separate symptoms, triggers, root causes, and contributing factors; build a multi-source UTC timeline; test competing hypotheses; measure both HTTP and business impact; safeguard sensitive evidence; and drive tracked actions with clear owners and pass criteria.

With Apache Tomcat, an RCA must examine the full stack: OS/containers and permissions; JDK/JVM/GC; Catalina lifecycle; Connectors/Executors; WAR/Servlets/classloaders; sessions/security; JNDI/databases; reverse proxies/LBs; and logging/monitoring. A live process does not prove Context readiness, HTTP 200 does not prove transaction correctness, and a green dashboard does not prove logs or metrics pipelines are intact. Remediation is truly finished only when **failure-mode tests, canary/production evidence, and observation windows** confirm the mechanism is controlled without introducing new risk.

## References

- [Google SRE Book — Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/)
- [Google SRE Workbook — Postmortem](https://sre.google/workbook/postmortem/)
- [Google SRE Book — Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Cluster/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Spring Boot — Actuator Endpoints and Health Groups](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Metrics and Observability](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [OpenTelemetry — Observability Primer](https://opentelemetry.io/docs/concepts/observability-primer/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
