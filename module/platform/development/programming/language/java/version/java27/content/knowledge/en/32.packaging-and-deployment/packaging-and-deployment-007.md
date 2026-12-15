# Post-Deployment Monitoring, Rollout, and Version Recovery in Java 27

In the **Packaging and Deployment** chapter of the **Java 27** track, a passing build or a container reaching `Running` status does not mean a release is safe. Failures triggered only under real traffic may reside in the database, JVM resources, message protocols, business logic, or interactions between old and new versions.

A sound release process must continuously perform three activities: **observe post-deployment impact**, **introduce the new version in a controlled manner (rollout)**, and **recover service when faults occur (rollback or roll-forward)**. These decisions rely on concrete evidence, not merely on a deploy command returning exit code `0`.

Java 27 provides current tooling including **Java Flight Recorder (JFR)**, **`jcmd`**, **Unified JVM Logging**, and **JMX/MXBeans**, alongside a telemetry ecosystem of metrics, logs, and distributed traces. At the infrastructure layer, teams can employ rolling updates, canary deployments, blue-green deployments, or feature flags. This lesson uses Kubernetes to illustrate several operational commands, though **Java applications are not required to run on Kubernetes**.

> **Critical principle:** reverting to an older image or JAR **does not automatically undo database schema changes, mutated data, published messages, completed transactions, or external secrets/configuration**. A rollback plan must be designed prior to rollout.

## 1. Distinguishing Build, Artifact, Release, Deploy, and Rollout

| Term | Meaning | Example |
| --- | --- | --- |
| **Build** | Converts source into a distributable output | `orders.jar`, modular JAR, or image |
| **Artifact** | Deployable unit identified by version/hash | Image with SHA-256 digest |
| **Release** | Version chosen to ship to an environment | Release `2.4.0` |
| **Deploy** | Places artifact/config into the runtime environment | New Pods created |
| **Rollout** | Gradually increases instances or traffic serving the release | 5% → 25% → 100% |
| **Rollback** | Reverts to a prior compatible app/traffic state | Shifts routing back to stable |
| **Roll-forward** | Ships a new fix instead of reverting | Hotfix `2.4.1` |

A Deployment can report all Pods `Ready` yet still harbor business bugs such as duplicate order creation. Conversely, a failed deploy may have zero user impact if traffic was never shifted to that version.

### 1.1. Gated Release Lifecycle

```text
Commit + tests
       |
       v
Build immutable artifact + scan
       |
       v
Staging: smoke, contract, migration
       |
       v
Stable A  <--------- Canary B (small traffic)
       |                     |
       |               Measure metrics & test
       |                     |
       |              +------+------+
       |              |             |
       |            FAIL           PASS
       |              |             |
       v              v             v
   Keep A         Stop B       Ramp traffic to B
                                       |
                                       v
                                100% + soak
                                       |
                                       v
                               Record release evidence
```

The workflow must include a **pause** mechanism; traffic must never increase automatically merely because a fixed timer expired.

## 2. Defining Success via SLIs, SLOs, and Business Impact

- **SLI:** an observable measurement, such as the ratio of requests succeeding under business criteria.
- **SLO:** the target for an SLI over a defined time window.
- **Error budget:** the acceptable deviation from an SLO, balancing release velocity against reliability.

A simple formula:

\[
\text{Success rate} =
\frac{\text{Operations fulfilling contract successfully}}
{\text{Total valid operations accepted}}
\]

Not every HTTP `4xx` indicates a system fault; `400` on invalid input can be the right response. Conversely, an HTTP `200` returning a wrong monetary total is a **severe defect** even if `5xx` rates do not budge.

| Service Type | Business Metric | Technical Metric |
| --- | --- | --- |
| REST API | Orders created accurately, no duplicates | 5xx, timeouts, p95/p99 |
| Payments | No duplicate charges, accurate reconciliation | Gateway failures, timeouts, pending count |
| Queue worker | Messages completed accurately without loss | Queue age, lag, retries, DLQ |
| Batch job | Correct results before deadline | Duration, exit code, resource usage |
| Streaming | Continuous sessions, clean reconnects | Disconnect rate, backpressure |

**No single rollback threshold fits every system.** Each release plan should document approved metrics and thresholds grounded in risk tolerance and real baselines.

## 3. Four Golden Signals and JVM Metrics

Four foundational observability groups:

| Signal | Examples | What You Need to Know |
| --- | --- | --- |
| **Traffic** | Requests/s, operations/s | Is there enough traffic to evaluate? |
| **Errors** | HTTP 5xx, business errors | Did the new version raise error rates? |
| **Latency** | p50/p95/p99 | Are users waiting longer? |
| **Saturation** | Queue depth, CPU, DB-pool pending | Is any resource nearing exhaustion? |

For Java 27, also correlate:

- **Post-GC heap used**, allocation rate, GC count and pauses.
- **RSS/process memory** and native resources, not just `-Xmx`.
- **JVM, GC, and compiler thread CPU**, plus container CPU throttling.
- **Active tasks and virtual threads** via appropriate tools.
- **Connection pools**: active, idle, pending, and checkout hold duration.
- **Executor queues**: running/queued tasks, rejected task count.
- **JIT code cache, metaspace, direct buffers, file descriptors** as needed.
- **Startup/readiness duration**, restart/`OOMKilled` counts.
- **Worker throughput and queue age** for non-HTTP services.

### 3.1. Understanding Heap and Memory Limits Properly

Java heap is not total process memory. Metaspace, code cache, thread stacks, direct buffers, and native libraries carry separate footprints. Setting `-Xmx` right against the container RAM limit risks **OOM-kills** even before the heap exceeds `-Xmx`.

Rising heap right after startup can simply reflect valid cache warm-up. Suspecting a memory leak requires observing **post-GC live set** across multiple cycles and object retention, not a single snapshot.

### 3.2. Taking a Heap Snapshot with Standard Management APIs

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public class HeapSnapshot {
    public static void main(String[] args) {
        MemoryUsage heap =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.println("used = " + heap.getUsed());
        System.out.println("committed = " + heap.getCommitted());
        System.out.println("max = " + heap.getMax());
    }
}
```

`max` may return `-1` per contract when undefined. Under JPMS, add `requires java.management;`. This snippet only prints a snapshot; production systems typically export telemetry via JMX, exporters, or controlled instrumentation frameworks.

## 4. Logs, Metrics, Traces: Tying Telemetry to the Release Version

Different signal channels answer different questions:

| Signal Type | Question |
| --- | --- |
| **Metrics** | How much are errors, latency, and saturation changing? |
| **Structured logs** | At which step did the failure occur, and why? |
| **Distributed traces** | In which service/span was time spent? |
| **JFR** | Where is the JVM spending CPU, allocating, or blocking on locks? |

Every telemetry stream should link back to the **exact running artifact**:

```text
service.name = orders
service.version = 2.4.0
deployment.environment = production
release.id = release-20261127-01
image.digest = sha256:...
```

You can use **OpenTelemetry Java** to correlate traces, metrics, and logs with appropriate resource attributes and semantic conventions. Never mix arbitrary app labels into a standard without checking their actual semantics.

### 4.1. Structured Log Example

```json
{
  "time": "2026-11-27T13:40:00Z",
  "level": "ERROR",
  "service": "orders",
  "version": "2.4.0",
  "operation": "createOrder",
  "trace_id": "example-trace-id",
  "error_type": "DownstreamTimeout"
}
```

Never log access tokens, passwords, card data, or sensitive payloads. Trace IDs aid correlation; they are not credentials.

### 4.2. Avoiding Unbounded Metric Cardinality

A metric like:

```text
http_requests_total{release="2.4.0",route="/orders",status="500"}
```

works well when labels belong to bounded sets. Conversely, using `request_id`, `user_id`, or full URLs containing UUIDs as metric labels creates unbounded time series, inflating costs and overloading metrics backends. Keep per-request identifiers in authorized logs and traces.

## 5. Baselines and Fair Canary Comparisons

Before sending traffic to version B, record:
1. Version A's SLIs/SLOs over a comparable time window.
2. Traffic mix by route, tenant, region, or key request types.
3. Active alerts and independent downstream changes.
4. Running versions/configs/schemas and exact deploy timestamps.
5. Concurrent events: campaigns, batch runs, DB maintenance, autoscaling.

If B receives only 5% of traffic, service-wide error averages can look calm even while B fails heavily. Compare **A and B across equivalent cohorts**.

```text
Stable A                 Canary B
route=/orders            route=/orders
error rate               error rate
p95/p99                  p95/p99
DB-pool pending          DB-pool pending
GC pause                 GC pause
```

Cohorts can still differ in cache warmth or customer data skew. Do not confuse correlation with causation; log traffic assignment and inspect traces.

**At low request volumes**, a single error can yield a 100% rate. Release gates need **minimum sample counts**, sufficient observation windows, and synthetic/smoke checks when live volume is low.

## 6. Startup, Liveness, and Readiness Are Not the Same

Kubernetes and many orchestrators define:

| Probe | Meaning | Typical Action on Failure |
| --- | --- | --- |
| **Startup** | Has the app finished initializing? | Grants more startup time or restarts if threshold exceeded |
| **Liveness** | Does the process need a restart to recover? | Restarts container after repeated failures |
| **Readiness** | Can this instance safely accept new traffic? | Temporarily removes Pod from Service endpoints |

**Do not use liveness to run heavy checks on every dependency.** A flaky database can force cascading restarts across all Pods. Nor is readiness a “deep scan of every external system every few seconds”; it should reflect **current serving readiness** without needless flapping.

Logic examples:
- Required config not yet loaded: not ready.
- Listener down: not ready or startup failure.
- Optional recommendation service down while core API works: can remain ready in degraded mode.
- App draining during shutdown: stop admitting new work.

### 6.1. Working Example: Health Endpoints in Java 27

Minimal sample using the `jdk.httpserver` JDK module. **This is a demo**, not a replacement for production HTTP frameworks or lifecycle managers.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ProbeDemo {
    private static final AtomicBoolean READY = new AtomicBoolean();

    private static void reply(
            HttpExchange exchange, int code, String message)
            throws IOException {
        byte[] body = message.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=UTF-8"
        );
        exchange.sendResponseHeaders(code, body.length);
        try (var out = exchange.getResponseBody()) {
            out.write(body);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0
        );

        server.createContext("/livez",
            exchange -> reply(exchange, 200, "alive"));

        server.createContext("/readyz", exchange -> {
            boolean ready = READY.get();
            reply(exchange, ready ? 200 : 503,
                ready ? "ready" : "not-ready");
        });

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            READY.set(false);
            server.stop(5);
        }, "probe-shutdown"));

        server.start();
        // In production: flip to true only after required init steps finish.
        READY.set(true);

        System.out.println("http://127.0.0.1:8080/readyz");
    }
}
```

Test commands:

```text
javac --add-modules jdk.httpserver ProbeDemo.java
java --add-modules jdk.httpserver ProbeDemo
```

In another terminal:

```text
curl -i http://127.0.0.1:8080/livez
curl -i http://127.0.0.1:8080/readyz
```

This example binds loopback and therefore **cannot be reached by kubelet or other containers over the Pod IP**. Real deployments must bind an appropriate port/interface and guard management endpoints with network policies. Furthermore, `HttpServer.stop(5)` is a best-effort illustration and does not guarantee draining all connection or request types.

## 7. Immutable Artifacts: A Prerequisite for Reproducible Rollbacks

A mutable tag like `latest` can be overwritten. Rolling back via an unpinned tag may pull a different artifact from what originally ran stably.

Release records should capture:

```text
releaseId       = release-20261127-01
appVersion      = 2.4.0
gitCommit       = <full-commit>
artifactSha256  = <sha256>
imageDigest     = sha256:<digest>
javaRuntime     = <exact-vendor-and-build>
configRevision  = <revision>
schemaRange     = <compatibility-contract>
```

This is illustrative data, not a rigid schema for a specific tool.

### 7.1. What to Retain Alongside a Release

- **Digest-verified** artifact/JAR/container image.
- Build metadata and dependency/SBOM records per policy.
- Exact JDK version, CPU/OS architecture, and runtime build.
- Config revision, feature flags, and secret lookup references (**never raw secrets**).
- Release notes, changelogs, schema/message changes, and rollback history.
- Test evidence and passed gate criteria.

### 7.2. When Using `jlink` or `jpackage`

Java 27 offers `jlink` to create modular runtime images and `jpackage` for platform application packages. When a release ships a **custom runtime**, a reliable rollback must restore **both the application code and its matching runtime**. Never assume an older JAR will run cleanly on any newer custom runtime if modules, providers, or native dependencies are missing.

Immutable artifacts are also **never an excuse to delay security patching**. Maintain clear rebuild, rotation, and supported-version policies.

## 8. Four Rollout Strategies

### 8.1. Rolling Update

Replaces old instances A with B step by step:

```text
A A A A
A A A B
A A B B
A B B B
B B B B
```

Characteristics:
- A and B run concurrently temporarily; data/schemas/messages must stay compatible.
- Readiness governs when new instances begin serving.
- Requires capacity headroom for `maxSurge` to avoid reducing availability.
- **Does not natively provide exact 5% weighted traffic routing.**

### 8.2. Canary

Splits traffic by weight or cohort:

```text
Stable A 95%    <--- gateway/router ---> Users
Canary B  5%           |
                      v
                 Compare metrics
                 PASS -> 25% -> 50% -> 100%
                 FAIL -> stop B, keep A
```

Usually requires an ingress/gateway/service mesh or weighted routing mechanism. Never treat `replicas: 1` alongside `replicas: 19` as a guarantee of exactly 5% of requests reaching B.

### 8.3. Blue-Green

Prepares both environments A and B and flips traffic routing:

```text
Blue:  A (production traffic)
Green: B (ready + smoke tests)

After cutover:
Blue:  A (standby)
Green: B (production traffic)
```

Fits well when extra capacity is available and fast cutover is desired. Must still handle in-flight requests, WebSocket sessions, shared databases, and data compatibility.

### 8.4. Recreate

Stops A before starting B. Sometimes required when mixed versions are disallowed, single-writer constraints apply, or a maintenance window is scheduled, though it **causes downtime**.

| Strategy | Advantage | Must Control |
| --- | --- | --- |
| Rolling | Gradual replacement using existing capacity | Mixed versions, readiness |
| Canary | Limits blast radius | Traffic weights, sample size, gates |
| Blue-green | Fast cutover and traffic revert | Double capacity, shared state |
| Recreate | Never runs two versions simultaneously | Downtime, recovery |
| Feature flag | Disables a feature without changing images | Flag state, already-written data, flag lifecycle |

Feature flags can limit a feature's blast radius, **but do not replace rollback** when the JVM crashes, schemas break compatibility, or corrupt data has been written.

## 9. Kubernetes Deployment Example with Readiness Control

This manifest is a **learning example**; substitute real digests, namespaces, probes, resource sizing, and security contexts for your system. `ProbeDemo` in Section 6 binds loopback and is therefore **not directly suitable** for HTTP probes over Pod IPs.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  labels:
    app: orders
spec:
  replicas: 3
  revisionHistoryLimit: 10
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
        app.kubernetes.io/version: "2.4.0"
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example.invalid/orders@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
```

`REPLACE_WITH_REAL_DIGEST` is a placeholder, **not a deployable digest**.

Key meanings:
- `maxSurge: 1`: permits creating one extra Pod during rollout.
- `maxUnavailable: 0`: avoids proactively reducing available replicas during rolling updates; still requires sufficient capacity and matching policies.
- `minReadySeconds: 10`: requires the Pod to stay continuously ready before counting as Available.
- `progressDeadlineSeconds: 600`: marks the rollout as stalled if progress stalls past deadline; **does not auto-rollback**.
- Startup probe gives initialization extra leeway; liveness/readiness begin once startup succeeds.
- Probes do not automatically verify all business paths.
- `terminationGracePeriodSeconds` is the container's shutdown budget, not unlimited time.

Values like 5, 10, 24, 45, or 600 seconds are illustrative. Measure **startup duration, request deadlines, capacity, and CPU throttling** before choosing values.

## 10. Per-Stage Release Gates

A canary plan can be structured as follows:

| Step | B Traffic | Criteria Before Increasing |
| --- | ---: | --- |
| Preflight | 0% | Artifact, config, schema compatibility, and baseline PASS |
| Smoke | Internal only | Startup, core APIs, auth, DB/messaging PASS |
| Initial canary | 5% | Errors, latency, and business metrics within guardrails |
| Mid canary | 25% | Sufficient sample size; GC/memory/DB pool stable; no backlog |
| Wide canary | 50% | SLOs and data stable under live load |
| Full rollout | 100% | Gates + accountable owner sign-off |
| Soak | 100% | Continued monitoring across representative load/business cycles |

**Do not apply a fixed 5 minutes to every system.** An hourly batch job requires a longer observation window, whereas an API serving thousands of requests per second quickly accumulates large sample sizes.

### 10.1. Automated Gates Need Protective Guardrails

A policy can verify:
1. Minimum request/operation volume matching workload scale.
2. Canary error rate/latency within approved bounds relative to stable.
3. Zero crash loops, OOM-kills, or DB-pool saturation past guardrails.
4. Zero severe business defects: miscalculated money, dropped messages, cross-tenant leaks.
5. Zero unexplained active release alerts.

Once **data corruption, data exposure, or irreversible financial side effects** are confirmed, **halt expansion immediately** per runbook without waiting to reach statistical sample thresholds.

## 11. JDK 27: Analyzing Warm-Up and Resource Regressions

A freshly started JVM spends CPU on class loading, JIT compilation, and cache warming. Post-deploy metrics can therefore differ from version A instances that have run for hours.

| Symptom | Possibly Normal | When Worth Investigating |
| --- | --- | --- |
| Elevated CPU at startup | JIT, class initialization | Fails to subside; request timeouts |
| Rising heap used | Initial cache population | Post-GC live set continues climbing |
| Growing code cache | JIT emitting machine code | Near capacity or compilation disabled |
| Increased GC activity | Allocation rising with load | Pauses or throughput breach thresholds |
| High virtual thread count | Concurrent I/O tasks | Many tasks stuck unfinished; downstream backlog |
| Rising RSS with flat heap | Non-heap native memory | Approaching container memory limit |
| Slow readiness | Warm-up or dependency init | Exceeds startup budget or init failure |

Compare under **equivalent workloads**, evaluate A vs B side-by-side, and correlate with health and latency. Never conclude “Java 27 has a memory leak” from a single heap snapshot right after startup.

## 12. Graceful Shutdown During Version Replacement

An orchestrator may ask a Pod to stop. The Java application must:
1. Stop accepting new requests/jobs or drop readiness when draining.
2. Finish or cancel in-flight tasks within a deadline.
3. Ensure transactions commit or roll back per contract.
4. Ack/nack/requeue messages cleanly to avoid loss or duplication.
5. Close HTTP clients, JDBC pools, executors, streams, and owned resources.
6. Exit within the orchestrator's grace window.

Java supports shutdown hooks:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    // Transition state to draining.
    // Stop accepting new tasks.
    // Wait for or cancel in-flight work per policy.
    // Close application-owned resources.
}));
```

**Shutdown hooks do not run in all situations**, such as `SIGKILL`, power loss, or kernel OOM-kills. They do not replace idempotency and sound transaction design.

### 12.1. `preStop` Does Not Grant Free Extra Time

In Kubernetes, `preStop` execution time counts **inside** `terminationGracePeriodSeconds`. A hook consuming nearly the entire grace period leaves the process insufficient time to finish shutting down after receiving `TERM`.

Draining design must account for:
- Request and streaming session deadlines.
- Message visibility timeouts and checkpoints.
- Load balancer endpoint propagation lag.
- DB transaction and lease lifecycles.
- Capacity of the remaining instances.

Never put a long `sleep` in `preStop` as a default workaround without verifying why and budgeting total time.

## 13. Deep Observation with `jcmd`, JFR, and GC Logs
When regressions happen, pick the tool matching the symptom rather than running heavy dumps merely because a dashboard alerted.

### 13.1. Identifying the Right JVM

```text
java --version
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

Inside containers, PIDs and attach permissions depend on namespaces and configuration. Target only authorized JVMs to avoid collecting data from unrelated services.

### 13.2. Java Flight Recorder (JFR)

Enable a time-bounded recording during investigation:

```text
jcmd <pid> JFR.start name=PostDeploy settings=profile duration=60s filename=post-deploy.jfr
jcmd <pid> JFR.check
```

JFR captures CPU samples, object allocations, GC, thread contention, and I/O depending on event settings. Use Java Mission Control or compatible tools to correlate events with rollout timestamps.

Do not assume `settings=profile` enables every event at maximum detail. Inspect the active JFR configuration if expected events are absent. `.jfr` files can contain sensitive data; enforce appropriate access controls, size bounds, and retention.

### 13.3. Thread Dumps

```text
jcmd <pid> Thread.print -l
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

In Java 27, `Thread.dump_to_file` is the right choice when inspecting **many virtual threads**, including ones not fully represented in traditional thread dumps. It does not automatically prove deadlock and is not a strictly atomic snapshot across all threads.

Seeing many `WAITING` threads **is not enough** to conclude the system is stuck: workers may simply be waiting cleanly on a queue. Compare **multiple dumps**, stack traces, contended resources, and pool/queue metrics before forming hypotheses.

### 13.4. Heap and GC Logging

```text
jcmd <pid> GC.heap_info
```

When launching a runnable JAR, Unified Logging can be configured at startup:

```text
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar orders.jar
```

This command illustrates **startup configuration** only, not live flags applied verbatim to a running process. To adjust logging at runtime, check which diagnostic commands the target JVM supports and evaluate performance impact.

**Do not take heap dumps reflexively** when the primary symptom is request timeouts: heap dumps can pause the application significantly, consume substantial disk space, and capture sensitive data. Collect them only with proper authorization and clear necessity.

### 13.5. Which Tool to Prioritize?

| Symptom | What to Observe |
| --- | --- |
| Rising p99 and high CPU | JFR CPU/execution samples; GC, compiler, application code |
| Rising DB pool pending count | Connection checkout duration, slow queries, thread stacks |
| Rising RSS with flat heap | Native memory, direct buffers, metaspace, thread stacks |
| Rising post-GC heap live set | GC statistics, allocation profiling, retention |
| Many unfinished virtual threads | `Thread.dump_to_file`, task metrics, and downstreams |
| Readiness fails at startup | Init logs, configuration, modules/runtime, dependency readiness |
| `OOMKilled` | Container memory limit, RSS, heap/native memory, traffic mix |
| `CrashLoopBackOff` | Container exit code, startup logs, probes, config/secrets |

## 14. Hypothetical Scenario: Canary Triggers Database Bottleneck

Suppose two versions are running:

- Stable `orders:2.3.9`, serving 90% of traffic.
- Canary `orders:2.4.0`, serving 10% of traffic.

After an observation window, **illustrative metrics** show:

| Metric | Stable | Canary |
| --- | ---: | ---: |
| Requests/s | 450 | 50 |
| HTTP 5xx | 0.2% | 4.5% |
| p95 latency | 180 ms | 650 ms |
| Pending JDBC connections | 1–3 | 35 |
| Post-GC heap used | ~380 MiB | ~390 MiB |
| Container restarts | 0 | 0 |

**Sound reasoning:** canary exhibits sharp increases in errors, latency, and DB pool waiting; there is no clear sign of a memory leak because post-GC heap is comparable. The new version likely introduced slower SQL, longer transactions, or extra DB round-trips.

Workflow:

1. **Halt canary expansion**.
2. Verify traffic mix/cohorts across both versions.
3. Inspect distributed traces of slow requests for JDBC spans.
4. Check active/pending connections, checkout duration, slow queries, and DB locks.
5. Capture JFR or thread dumps if needed to locate where tasks block.
6. If linked to the new release and exceeding gates, **shift traffic back to stable** per runbook.
7. Test the SQL/transaction fix in staging before rolling out again with clear gates.

**Do not conclude “the Java 27 JVM has a memory leak”** solely from hung requests or a single transient heap reading.

## 15. Monitoring and Rolling Back a Kubernetes Deployment

With operational access in the target namespace, inspect:

```text
kubectl -n production get deployment orders
kubectl -n production describe deployment orders
kubectl -n production rollout status deployment/orders
kubectl -n production rollout history deployment/orders
```

To revert to a confirmed stable revision:

```text
kubectl -n production rollout undo deployment/orders --to-revision=<known-good-revision>
kubectl -n production rollout status deployment/orders --timeout=180s
```

`<known-good-revision>` is a placeholder to replace with a verified revision from history. This is a **sample runbook, not commands run against any live system**.

### 15.1. Practical Scope of `rollout undo`

Kubernetes Deployment revisions store changes to the **Pod template**. Rolling back a revision does not automatically:

- Revert SQL schemas or written rows.
- Restore independently edited ConfigMaps or Secrets.
- Undo published or consumed messages.
- Reverse sent emails or financial payments.
- Restore overwritten files or object storage.
- Revert gateway routing rules independent of the Deployment.
- Guarantee the old custom runtime image still resides in the registry.

`kubectl rollout undo` succeeding is only **one step** in restoring service; continue monitoring traffic, errors, latency, data, and background workers.

### 15.2. `revisionHistoryLimit` and Artifact Retention

If Kubernetes pruned old ReplicaSets due to history limits, the revision needed for `undo` may be gone. Retain **artifact digests** and immutable metadata in the registry under a clear retention policy so tested prior images can be redeployed even if Deployment history is absent.

Rolling back by mutable tag risks pulling overwritten bytes. This is why pinning versions by digest is essential.

### 15.3. For Canary or Blue-Green, Revert at the Right Layer

When traffic is split by a gateway or service mesh, the primary recovery step may be **setting canary weight to 0%** or switching routes back to the blue pool. Reverting only the Deployment image without adjusting traffic routing may be insufficient.

After shifting back:
- Does stable have enough capacity to absorb full traffic?
- Are active in-flight requests drained or cancelled per contract?
- Are broken-version workers/jobs still causing side effects?
- Have all routes/regions/tenants switched back to stable?

## 16. Application Rollback Does Not Mean Data Rollback

A release touches code, configuration, database schemas, message formats, and external side effects. These evolve on independent lifecycles:

```text
Application A  -> Schema S1
      |
      +--> Deploy B + Schema S2
                  |
                  v
          B writes new data
                  |
            B hits errors
                  |
             Rollback code to A
                  |
                  v
       Can A read S2 and B's data?
```

If the final answer is **no**, rolling the JAR/image back to A can trigger even worse failures.

Before releasing, build a **compatibility matrix**:

| Component | A + old state | A + new state | B + old state | B + new state |
| --- | --- | --- | --- | --- |
| DB schema | Must know | Must test | Must test | Must know |
| Message payload | Must know | Must test | Must test | Must know |
| Cache content | Must know | Must test | Must test | Must know |
| Config/secrets | Must know | Must test | Must test | Must know |

Not every cell must be supported forever, but the **rollout and rollback compatibility window** must be clearly defined.

## 17. Database Migrations via Expand–Migrate–Contract

Suppose version A uses column `display_name`, and version B wants to rename it to `full_name`.

If a migration drops `display_name` immediately, version A breaks during rolling updates or rollbacks.

A safer approach:

```text
A reads/writes display_name
          |
          v
EXPAND: add full_name, keep display_name
          |
          v
MIGRATE: backfill data, implement compatible read/write
          |
          v
B supports transition phase
          |
          +--> If rollback: A can still read S2
          |
          v
CONTRACT: drop display_name once no A/caller depends on it
```

### 17.1. Estimate Backfill Costs Up Front

Schema changes can impact:
- Migration duration and database locks.
- Index creation, disk I/O, and replication lag.
- Rows updated concurrently during backfill.
- Transaction sizes, deadlocks, and consistency.
- Recovery if a migration partially completes.

Never assume every migration can **roll down** cleanly via reverse SQL. Once data is dropped, `ADD COLUMN` does not restore lost values. Backup/restore also carries RPO/RTO bounds and can lose valid updates made after the backup.

### 17.2. Control When Old Columns Are Dropped

Perform contract cleanup only when:
1. All applications and consumers that might revert have been accounted for.
2. Zero old-version instances remain running.
3. The rollback window has closed or an alternate compatibility plan is ready.
4. New data has been reconciled.
5. The migration was tested on representative data with a sound rollback/restore plan.

**Never treat a single “successful” deploy as sole permission to drop the old column.**

## 18. Messages, Background Workers, and Side Effects

For queues, Kafka, and batch jobs, HTTP health and Deployment readiness are insufficient to prove business correctness.

Metrics to watch:

| Workload | Post-Release SLI/Metric |
| --- | --- |
| Kafka/queue consumer | Lag, queue age, retries, DLQ, processing duration |
| Job scheduler | Job success, schedule delay, duplicate executions |
| File processor | File checksums, duplicate processing, output integrity |
| Payments | Settlement, idempotency conflicts, compensating events |
| Streaming worker | Checkpoints, state compatibility, backpressure |

### 18.1. Risks When Rolling Back Consumers

Suppose B published a new message schema; after rollback, A consumes that message and fails to parse it. Or suppose B wrote to the database and crashed before acking; A reprocesses the message and triggers a duplicate side effect.

Define clearly:
- Forward/backward message compatibility.
- Schema versioning and unknown-field handling.
- Idempotency keys and deduplication.
- Ack/nack, checkpoints, retries, and poison-message policies.
- Can B's consumers be paused without losing queued data?
- Can A read B's state/checkpoints?

**Rolling back a worker does not undo transactions already executed.** Reconciliation or business *compensating actions* may be required.

### 18.2. Virtual Threads Do Not Solve Downstream Resource Limits

In Java 27, virtual threads excel at high-concurrency I/O waits, yet do not turn a database into an infinite connection source. When virtual thread counts climb against a pool of a few dozen DB connections, tasks queue up on the pool.

Measure **waiting tasks, DB pool pending count, timeouts, and queue age**. Do not artificially cap virtual threads with a tiny pool as a substitute for real resource bounds; use connection pools, semaphores, or rate limiting appropriately.

## 19. When to Choose Rollback, Roll-Forward, or Feature Toggle?

| Situation | Action Worth Considering |
| --- | --- |
| New feature buggy, safe feature flag exists | Disable feature first to cut blast radius |
| Code B buggy, A remains data/config compatible | Roll traffic/image back to A |
| Schema B broke compatibility with A | Roll-forward/hotfix or approved data plan |
| B executed corrupt side effects | Kill switch + reconciliation/compensation; rollback alone is insufficient |
| Secrets/keys were rotated | Verify whether A can use current credentials |
| A has a critical recalled security vulnerability | Do not blindly revert to A; pursue safe remediation |
| Registry lacks old artifact | Use archived version/remediation via authorized pipeline |
| DB/downstream having independent outage | Do not blame B without evidence |

These are reasoning heuristics, not automated rules. Authorization and impact govern real decisions.

### 19.1. Do Not Fix Incidents by Changing Many Variables at Once

If a single release changes the Java runtime, database schema, container resources, and business logic together, isolating root cause becomes hard. Stage risky changes when possible, maintain clear provenance, and use feature flags or canaries to contain blast radius.

## 20. Alerting and On-Call Ownership

Every release needs clear human or automated accountability:
- Who is authorized to **pause rollout** and shift traffic?
- Who decides rollback vs roll-forward?
- Who verifies DB migrations and message compatibility?
- Who handles side effects involving financial or data loss?
- Who signs off when the soak window completes?

Sample alert format (illustrative numbers):

```text
[ALERT] orders release=2.4.0 canary
Window: 10 minutes
Impact: errors and p99 above approved release gates
Canary 5xx: 3.5% ; Stable 5xx: 0.2%
Additional: DB pool pending increased
Action: pause promotion; validate safe traffic rollback
Owner: release on-call
```

Avoid paging on every single `500` request. Tune thresholds to traffic volume, sliding windows, and severity. However, **data loss, data leaks, or erroneous financial transactions** may demand immediate alerting without waiting for large sample counts.

### 20.1. Protecting Diagnostic Data

Logs, traces, JFR recordings, and heap dumps can hold sensitive information. Enforce access controls, retention, and secret redaction; never post raw dumps to public trackers or share outside authorized scope.

## 21. Safe Deployment Runbook

### 21.1. Before Opening Traffic

1. Lock artifact: version, digest, build commit, exact JDK/runtime.
2. Verify tests, scans, provenance, and SBOM per policy.
3. Have baseline SLOs, dashboards, alerts, and traces/JVM telemetry ready.
4. Assess migration/schema/message compatibility between A and B.
5. Stage the rollback artifact and confirm stable revision/config.
6. Identify release owner, approver, on-call, and escalation path.
7. Confirm surge capacity, DB pool/queue limits, and downstream budgets.
8. Run smoke/contract tests in an appropriate environment.
9. Verify readiness/startup/liveness probes and grace periods.
10. Prepare kill switches/feature flags for risky features if applicable.

### 21.2. During Each Rollout Stage

1. Route a small slice of traffic to B per plan.
2. Confirm the **actual running artifact** matches the intended digest/version.
3. Wait for startup and readiness to stabilize.
4. Run smoke checks on critical business paths.
5. Compare B's SLIs against A by cohort/route: errors, p95/p99, saturation.
6. Check JVM heap/GC/CPU and DB/queue/downstream health.
7. Ensure sufficient sample traffic or synthetic evidence.
8. If PASS, advance B; if FAIL, pause and evaluate recovery.
9. Timestamp every step for correlation with logs and traces.

### 21.3. Upon Reaching 100%

1. Maintain a **soak period** spanning major load/batch cycles.
2. Confirm zero faulty-version instances/workers remain active unintentionally.
3. Inspect queue backlogs, message retries, data integrity, and downstreams.
4. Record evidence, metric shifts, and any incidents observed.
5. Clean up old schemas/flags/artifacts only after the **rollback window** closes and compatibility holds.

## 22. Version Recovery Runbook When Faults Appear

### 22.1. Step A — Contain Impact

1. Halt promotion immediately.
2. Cut canary traffic to a safe level or toggle off the feature flag per authorization.
3. Stop/pause background jobs capable of corrupt side effects.
4. Record release ID, digest, config/schema versions, and fault onset timestamp.
5. Capture relevant metrics/traces/logs without exposing sensitive data.

### 22.2. Step B — Verify Rollback Feasibility

1. Is the old artifact retained and verified?
2. Can the old app read **current schema/data**?
3. Did the new version emit messages the old version cannot parse?
4. Do any transactions or records require compensation?
5. Does the stable pool have enough capacity when traffic returns?
6. Would rolling back violate security policy or reintroduce a patched flaw?
7. Who needs to approve and coordinate?

If reverting code breaks compatibility or loses data, follow the tested **roll-forward/mitigation plan** instead of blindly swapping images.

### 22.3. Step C — Revert the Right Layer

- Canary/blue-green: route traffic back to the stable pool.
- Rolling Deployment: revert the Pod template to the known-good digest/revision.
- Feature flag: disable the faulty behavior and confirm effect.
- Workers: pause/resume consumers, evaluate checkpoints/replays.
- Schema/data: follow approved backup/restore or compensating actions.
- Config/secrets: revert separate config revisions if needed and safe.

### 22.4. Step D — Confirm System Recovery

1. Do routing and running artifacts match the stable version?
2. Do available instance counts and readiness meet targets?
3. Have error rate, latency, queue age, and pool pending returned to baseline?
4. Are zero faulty-version scheduled jobs/consumers still running?
5. Have side effects and reconciliation items been addressed?
6. Has stability held over a sufficient post-rollback window?
7. Did the incident review add regression tests and preventive actions?

**A rollback command reporting success does not close the incident.** User experience, data integrity, and downstream health determine when the incident ends.

## 23. Rehearsing Rollbacks Before Emergencies Strike

A trustworthy plan is one that has been **practiced in an authorized environment**.

Scenarios worth rehearsing:

- A 5% canary fails and B traffic drops back to 0%.
- During a rolling update, new instances fail readiness.
- DB already ran an expand migration while code reverts to A.
- Message schema v2 is published and subsequently consumed by v1.
- A worker commits a transaction, crashes before acking, and restarts.
- A new secret/config breaks compatibility with the old version.
- Shutdown hits a long-running request reaching the grace period.
- Stable artifact is absent from node caches and must pull from the registry.
- A downstream service fails mid-rollout.
- Primary approvers are absent; runbook execution still succeeds.

Every drill needs **pass/fail criteria**, measured recovery times, and tracked data impacts. For critical systems, practice backup/restore and data reconciliation explicitly—not just `rollout undo`.

## 24. Common Misconceptions

| Misconception | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| Deployment Ready = release succeeded | Probes do not check all business logic | Track SLIs/metrics, smoke, and contract tests |
| Looking only at service-wide HTTP error rate | Small canary errors get diluted | Compare per version/cohort |
| No baseline needed | Cannot tell new regressions from pre-existing issues | Capture pre-deploy baselines |
| Having tag `latest` suffices for rollback | Mutable tags change contents | Retain immutable image digests |
| `kubectl rollout undo` rolls back the DB | Deployment manages only Pod template revisions | Plan schema compatibility and backups |
| Rename/drop columns in a single release | Old code may fail to read | Use expand–migrate–contract |
| Readiness always returns 200 | Pods receive traffic before ready | Tie readiness to actual serving state |
| Liveness calls every dependency | Downstream hiccups cause cascading restarts | Keep liveness lightweight; support degraded mode |
| `progressDeadlineSeconds` auto-rolls back | Merely reports stalled progress | Implement controller/human rollback policies |
| Rolling update gives weighted canary | Does not precisely govern traffic ratios | Use gateways, service meshes, or cohorts |
| Virtual threads allow unlimited DB calls | Pools and downstreams stay finite | Enforce resource limits and timeouts |
| `-Xmx` is total JVM RAM | Native memory lives outside heap | Track RSS, NMT, direct buffers, stacks |
| Rising heap = memory leak | May be normal warm-up or caches | Watch post-GC live set and retention |
| Rollback needs no schema compatibility check | A may fail to read B's data | Maintain compatibility matrices |
| Raising all timeouts avoids rollback | Masks bottlenecks instead of fixing them | Find root cause; keep sensible deadlines |
| Sleeping long in `preStop` ensures safe drain | Consumes grace budget | Implement verified lifecycle draining |
| A handful of requests suffices to pass gates | Statistically unreliable | Enforce minimum samples, soak, synthetic tests |
| Rolling back only HTTP Pods is enough | Workers/jobs still cause side effects | Control all consumers too |
| Always revert to old version regardless of security | Can reintroduce critical vulnerabilities | Use approved known-good versions |

## 25. Java 27 Release and Recovery Checklist

Before declaring a release stable:

1. [ ] Does the artifact have a pinned version, git commit, digest, and exact Java runtime?
2. [ ] Verified that the intended artifact is what actually deployed?
3. [ ] Baseline SLOs/SLIs, dashboards, and alerts established pre-rollout?
4. [ ] Errors, latency, traffic, and saturation segmented by version/cohort?
5. [ ] Business metrics tracking duplicates, corrupt data, and backlogs?
6. [ ] Startup, readiness, and liveness aligned with contracts?
7. [ ] Monitoring post-GC heap, GC pauses, RSS, CPU, and pools/queues?
8. [ ] Can JFR/`jcmd` be captured safely with proper permissions/retention?
9. [ ] Rolling/canary/blue-green strategy matched to data state?
10. [ ] Clear gates and accountable owners per rollout phase?
11. [ ] Versions A and B schema/message/cache compatible across transition window?
12. [ ] Database migrations following expand–migrate–contract or equivalent?
13. [ ] Critical side effects protected by idempotency/deduplication or compensation?
14. [ ] Graceful shutdown and connection draining tested?
15. [ ] Kill switches or feature flags ready where appropriate?
16. [ ] Known-good artifact/revision preserved without relying on `latest`?
17. [ ] Rollback procedures documented per layer: traffic, code, config, data, workers?
18. [ ] At least one recovery scenario rehearsed and timed?
19. [ ] Avoiding rollback to artifacts recalled for security vulnerabilities?
20. [ ] Metrics stayed healthy across the post-100% soak window?
21. [ ] Release record and follow-up actions archived per process?

**Conclusion:** Releasing a Java 27 application does not end at `java -jar` or when a Deployment reports Available. A release truly succeeds only when **users continue to be served accurately**, the system is observed with trustworthy evidence, and operators can **halt expanding faults, revert to a compatible state, or roll forward** without corrupting data or in-flight work.

## References

- [Oracle Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, `jcmd`, thread/GC/heap diagnostics.
- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): observing virtual threads and the scheduler.
- [Oracle Java SE 27 — `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): diagnostic commands and JFR.
- [Oracle Java SE 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): Unified Logging and JVM flags.
- [Oracle Java SE 27 — `jlink`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): creating custom runtime images.
- [Oracle Java SE 27 — `jpackage`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): application packaging.
- [Java SE 27 API — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap memory management.
- [OpenTelemetry — Java](https://opentelemetry.io/docs/languages/java/): metrics, traces, logs, and resource attributes.
- [OpenTelemetry — Java Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): Java agent, context propagation, and JMX.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, revision history, and rollout progress.
- [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): rollout status, pause/resume, and undo.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): roles of probes.
- [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): SIGTERM, grace periods, preStop, and draining.
- [Kubernetes — `kubectl rollout undo`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/): revision rollback command.
