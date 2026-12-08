# Controlled Restarts and Avoiding Masking Recurring Failures

## 1. Scenario: Tomcat "Self-Heals" Yet Users Still See Errors

A Java service running on Apache Tomcat terminates unexpectedly from time to time. Operators set `Restart=always` in systemd or enable container restart policies to bring the process back automatically. Minutes later, dashboards show the process "running" and alerts register only a brief blip. In reality, the service may have **crashed and restarted dozens of times**, severing active requests, wiping local sessions, churning database connections, and leaving the root failure untouched.

Another example: the app fails startup because a TLS secret is missing or database configuration is wrong. Each time the process dies, the container runtime restarts it; initial error logs get overwritten by new startup logs, startup probes hammer the database repeatedly, and the outage becomes a **crash loop**. Restarting cannot cure the root cause here—it merely repeats a broken action.

**Controlled restarts** mean recovering quickly from **likely transient** faults while enforcing rate caps, readiness verification, preserved failure history, stop/alert conditions, and root-cause workflows. **Restarting is not a health check, not a rollback, and not a substitute for incident investigation.**

This lesson belongs to the **Services and Containers** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`: covering Apache Tomcat architecture and operations as a Java Servlet container—from Connectors, Servlet lifecycle, classloaders, WARs, and sessions/JNDI to TLS, logging, monitoring, performance, and production troubleshooting. The focus is managing Tomcat lifecycles under **systemd, Docker/Compose, Kubernetes, and process supervisors**, across both standalone Tomcat and Spring Boot embedded Tomcat.

## 2. Learning Objectives

After this lesson, readers can:

1. Distinguish **process exits**, **health failures**, **readiness failures**, **deployment rollbacks**, **node failures**, and **pod/container replacements**.
2. Choose restart policies matching failure classes: transient, recoverable, unfixable by restarts, or misconfigured.
3. Apply retry caps, backoff intervals, and retry budgets to stop infinite crash loops.
4. Justify configurations of systemd `Restart`, `RestartSec`, `StartLimitIntervalSec`, and `StartLimitBurst`.
5. Distinguish Docker restart policies, Compose, PID 1 processes, and container lifecycles.
6. Distinguish Kubernetes `restartPolicy`, `CrashLoopBackOff`, startup/liveness/readiness probes, and Deployment rollouts.
7. Design shutdown/graceful termination suited to Tomcat Connectors, HTTP requests, JVMs, Servlets/Contexts, and background jobs.
8. Preserve evidence: exit reasons/codes, `OOMKilled`, previous-instance logs, JVM GC/JFR/heap diagnostics, and Pod events.
9. Diagnose restart loops caused by `OutOfMemoryError`, port bindings, bad configs, flawed probes, dependency outages, and resource exhaustion.
10. Write alerts and runbooks specifying **when to continue auto-restarting, when to halt retries, when to roll back, and when to page on-call**.

## 3. Terminology: Do Not Lump Every Error Into "Dead"

| Phenomenon | Meaning | Can restarting fix it? |
|---|---|---|
| **Non-zero process exit code** | JVM or launcher signaled error and exited | Maybe if transient; no if permanent config error |
| **Uncaught fatal signal / OS kill** | JVM died from signal or kernel/container kill | Depends on source: OOM will likely repeat |
| **Java `OutOfMemoryError`** | JVM failed to allocate in a specific region | Temporary relief only; fix leak/sizing |
| **Hung/unresponsive process** | Process alive yet failing to make progress | Restart sometimes helps, if backed by reliable liveness |
| **`Readiness=false`** | Instance should temporarily refuse traffic | **No restart needed** by default |
| **`Liveness=false`** | Instance deemed unable to progress normally | Orchestrator may restart after threshold |
| **Startup incomplete** | JVM/JIT/classloading/app bootstrap running | Give startup budget; stop premature liveness kills |
| **Crash loop** | Process boots, dies, and retries endlessly | Needs backoff, investigation, potentially rollback |
| **Container restart** | Rerunning container process inside Pod/container lifecycle | Does not necessarily create a new Pod |
| **Deployment rollout** | Replacing replicas/versions via controller | Not equivalent to a container restart |

**Services often still return HTTP 200 while critical features are broken.** For instance, `/health` only checks that the JVM responds while DB queries fail. Conversely, a 10-second DB blip does not mean the Tomcat JVM needs restarting. Health models must separate **alive**, **ready**, and **meeting business SLOs**.

### 3.1. Standalone and Embedded Tomcat: Different Entrypoints

- **Standalone Tomcat:** typically runs via `catalina.sh run`, service wrappers, or Tomcat images; WARs deploy as Contexts. One JVM can host multiple web applications.
- **Embedded Tomcat:** Spring Boot or Java `main` creates Tomcat inside the process, e.g. `java -jar orders.jar`. Restarts replace the whole application process.
- Both need supervisors tracking the real Java PID and forwarding shutdown signals. They differ in startup scripts, configs, workdirs, and Context teardown.

Never edit `server.xml` of a standalone Tomcat install expecting an executable JAR's embedded JVM to change restart behavior. Restart policies live in **systemd/containers/orchestrators**, JVM shutdown logic lives in **process/frameworks**, and rollbacks belong to **release platforms**.

## 4. Why Bounded Restarts Beat Infinite Restarts

Consider a service with a bug unfixable by restarts:

~~~mermaid
flowchart LR
    D[Process starts] --> E[Same invalid config]
    E --> X[Process exits]
    X --> R[Supervisor restarts immediately]
    R --> D
~~~

Unchecked, this loop:

- Burns CPU/IO endlessly on JVM bootstrap, classloading, GC, and dependency probing.
- Bombards DB/Redis/secret managers with connection storms, piling load onto failing dependencies.
- Drops active in-flight requests more frequently, causing proxy 502/503/504 errors.
- On multi-WAR JVMs, restarts healthy co-hosted apps to fix **one** broken app.
- Buries root causes as logs rotate rapidly, uptime resets, and dashboards track fresh PIDs.
- Prolongs incidents when responders mistake "running" for "healthy".

Good policies define **failure scope, attempt caps, cooldown delays, evidence capture, stop conditions, and escalation**.

### 4.1. Distinguishing Three Failure Classes

| Class | Examples | Sensible default action |
|---|---|---|
| **Transient recoverable faults** | Occasional random crash; brief resource blip recovering quickly | Retry/restart with backoff and monitoring |
| **Config/infra faults unfixable by restarts** | Missing keystore, persistent port conflict, wrong Java version in image, missing secret key | Halt retries after budget; fix config or roll back |
| **Degrading/progressive faults** | Memory leaks/OOM, disk full, thread leaks, GC thrashing | Conditional recovery to cut downtime, paired with immediate alerts/investigation |

Never classify failures strictly by **exit code**. Combine stderr/stdout, JVM error/GC logs, OS/container events, deploy timestamps, and metrics.

### 4.2. Three Questions Before Enabling Auto-Restart

1. **Which condition** actually triggers a restart—process exit, watchdog, failed health probe, or operator rolling restart?
2. **After how many failures** does the system stop retrying or move to long backoffs and page?
3. **Who retains evidence** explaining why the process died the *first* time—even after the instance is replaced?

A system lacking an answer to (3) may pass lab demos yet fail production incident triage.

## 5. Standard Control Loop: Restart, Observe, Escalate

~~~mermaid
flowchart TD
    F[Failure or process exit] --> CLASS{Failure class known?}
    CLASS -->|Planned stop/deploy| STOP[Do not blindly restart]
    CLASS -->|Transient or unknown| CAP{Within restart budget?}
    CLASS -->|Repeatable bad config| FIX[Block rollout and fix or rollback]
    CAP -->|Yes| LOG[Persist reason, exit code, logs and event]
    LOG --> BACK[Wait with bounded backoff]
    BACK --> START[Start new attempt]
    START --> READY{Ready and stable?}
    READY -->|Yes| MON[Serve traffic and monitor recurrence]
    READY -->|No| F
    CAP -->|No| HOLD[Stop retry storm / surface unavailable state]
    HOLD --> PAGE[Escalate to on-call]
    FIX --> PAGE
~~~

This diagram shows a **conceptual operational policy**, not an identical state machine implemented verbatim by systemd/Docker/Kubernetes. Some orchestrators keep retrying with backoff rather than halting permanently; operators then rely on **alerts, rollout gates, rollbacks, or manual intervention**.

### 5.1. Restart Budget

Example policy for a standalone service:

~~~text
Restart on unexpected failure
Wait 10 seconds between attempts
At most 5 start attempts within 5 minutes
On repeated failure: mark service failed and alert
Investigate first crash; do not auto-clear the counter blindly
~~~

This is an **illustrative policy**, not a universal rule. systemd enforces limits via `StartLimit*` and `RestartSec`; Kubernetes uses automatic backoff requiring added alerting and canary rollback logic.

### 5.2. Fixed Backoff, Exponential Backoff, and Jitter

- **Fixed delay:** simple (e.g., wait 10s per failure), yet synchronized replicas retry simultaneously.
- **Exponential backoff:** widens delays (e.g., 5 → 10 → 20 → 40s) up to a ceiling.
- **Jitter:** randomizes retry timing slightly so fleets do not hammer recovering downstreams in lockstep.
- **Retry budget:** caps attempt counts or retry cost within a time window.

Not every manager supports full exponential backoff/jitter identically across versions. **systemd commonly uses fixed `RestartSec`** with `StartLimit*`; Kubernetes kubelet applies version/feature-gate-dependent backoff. Never document specific Kubernetes backoff timings as immutable SLAs.

### 5.3. When Is a Service "Stable"?

Surviving 1 second and opening a socket does not prove recovery. Verify:

- Startup completed with valid critical configs/credentials.
- Readiness passes and key routes respond within bounds.
- Error rates and p95/p99 normalize under representative traffic.
- Minimum uptime passes without repeating the failure signature.
- Memory/CPU/DB connection pools stop climbing abnormally.

Track "restart succeeded" separately from "service recovered".

## 6. One Failure Can Trigger Multiple Loops

~~~mermaid
flowchart LR
    DB[(Database outage)] --> Q[Readiness fails]
    Q --> LB[Traffic shifts elsewhere]
    DB --> PROBE[Overstrict liveness check fails]
    PROBE --> K[Kubelet restarts Tomcat]
    K --> BOOT[Repeated JVM startup]
    BOOT --> DB
    K --> LOST[In-flight requests and local sessions lost]
~~~

**The flaw here is a semantically broken liveness check**: a DB outage renders features unready, yet restarting the JVM cannot fix the DB. Fleet-wide restarts trigger startup storms and connection churn that worsen the outage.

Proper design separates **can the process serve once dependencies recover?** (liveness) from **should it take traffic right now?** (readiness). Systems supporting degraded modes tailor readiness to endpoint contracts and SLAs rather than checking every dependency unconditionally.

## 7. systemd: Managing Tomcat as a Foreground Service

On Linux hosts without container orchestrators, **systemd** keeps the JVM running, restarts on failures, rate-limits starts, and captures logs in journald. Verify:

- **Startup:** which command systemd runs and which process becomes `MainPID`?
- **Shutdown:** does SIGTERM reach the real Java process or stop at a shell wrapper?
- **Restart:** which exits count as failures and how long is the cooldown?
- **Rate limits:** after how many failed starts does systemd stop retrying?
- **Readiness:** systemd seeing the process alive never proves HTTP readiness.

### 7.1. Sample Unit for Spring Boot Embedded Tomcat

~~~ini
# /etc/systemd/system/orders.service — lab example, do not deploy blindly
[Unit]
Description=Orders API (embedded Apache Tomcat)
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
EnvironmentFile=-/etc/orders/orders.env
ExecStart=/usr/bin/java -Xms512m -Xmx1536m -jar /opt/orders/orders.jar
Restart=on-failure
RestartSec=10s
TimeoutStartSec=90s
TimeoutStopSec=50s
KillSignal=SIGTERM
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

This is a **reference unit**; verify `/usr/bin/java`, user `orders`, artifacts, secrets, and cgroup/memory limits on your machine. Never paste straight into production without reviewing resources, permissions, startup dependencies, and app shutdown. Under `Type=simple`, systemd considers start complete once the process launches—without waiting for HTTP 200.

### 7.2. Why Use `Restart=on-failure`?

`Restart=on-failure` restarts when the process terminates unsuccessfully (non-zero exit codes, uncaught abnormal signals, timeout/watchdog failures per systemd rules), yet **does not auto-restart when an operator runs `systemctl stop`** cleanly.

Comparison:

| Setting | Common behavior | Notes |
|---|---|---|
| `no` | Never auto-restart | Failure leaves unit failed/stopped |
| `on-failure` | Retry on unsuccessful exits per systemd rules | Usually fits long-running services |
| `always` | Retry even on clean exits unless blocked by stop semantics | Can loop processes intending to exit cleanly |
| `on-abnormal` | Retry on abnormal terminations (signals/timeouts) | May skip normal non-zero exit codes |
| `on-watchdog` | Trigger on watchdog failures if configured | Requires `sd_notify` integration |

Exact exit cause/success matrices vary by systemd version. Some clean termination signals count as success for non-`oneshot` units; avoid claiming SIGTERM always equals exit 143 everywhere.

### 7.3. Rate-Limiting Starts

In the example above:

~~~ini
StartLimitIntervalSec=300
StartLimitBurst=5
Restart=on-failure
RestartSec=10s
~~~

If start attempts exceed 5 within 300 seconds, systemd halts retries and enters **`start-limit-hit`** / failed state. **`StartLimit` can apply to manual starts too**, not only `Restart`-triggered attempts. Counting rules vary by version and unit state; inspect `systemd.unit`/`systemd.service` docs.

Never set `StartLimitIntervalSec=0` just to "keep retrying forever": that disables rate limiting and invites startup storms. After fixing the error, `systemctl reset-failed` clears failure counters—running it *before* diagnosing hides critical loop evidence.

### 7.4. systemd Has No Built-In Tomcat Readiness

Under `Type=simple`, systemd knows the JVM started—**not** whether WARs deployed, schemas migrated, TLS Connectors bound, caches warmed, or readiness passed.

To use `Type=notify`/watchdog readiness, **the app or wrapper must actively emit `READY=1`/watchdog pings** via the systemd notify protocol. Switching `Type=simple` to `Type=notify` without sending notifications causes startup timeouts or false health failures.

Behind load balancers, let proxies/service discovery gate traffic via real readiness checks rather than treating `systemctl is-active` as API readiness.

## 8. Applying and Inspecting systemd Without Losing Evidence

In an authorized Linux staging environment:

~~~bash
# After approved unit changes:
sudo systemctl daemon-reload
sudo systemctl enable --now orders.service

# Inspect service state and failure reasons
systemctl status orders.service
systemctl show orders.service -p MainPID -p NRestarts -p ExecMainStatus

# Inspect history right before and during the incident
journalctl -u orders.service --since "2026-11-28 20:00:00" --no-pager
~~~

`NRestarts` or similar properties may be absent on older systemd versions; fall back to journald, unit status, and monitoring counters. Never rely on current restart counts as permanent history across reboots or recreations.

### 8.1. Handling "Start Request Repeated Too Quickly"

1. **Never immediately loop `reset-failed` and restart dozens of times.**
2. Read journald at the **first failure**, not just the final start-limit line.
3. Verify Java paths, working directory, file permissions, keystores, DB configs, and port conflicts.
4. Confirm `ExecStart` runs foreground and systemd tracks the real JVM PID.
5. Fix the bug or roll back the release before running `reset-failed`/starting.
6. Alert on `start-limit-hit` and repeated restarts.

Hitting the start limit is **an intentional circuit breaker** preventing infinite loops—not a "systemd bug".

### 8.2. PID Tracking and Shell Wrappers

Avoid:

~~~ini
ExecStart=/bin/sh -c 'java -jar /opt/orders/orders.jar &'
~~~

The shell exits while Java backgrounds, breaking `MainPID`, unit state, and signal delivery. If a wrapper script is unavoidable:

~~~bash
#!/bin/sh
exec /usr/bin/java -jar /opt/orders/orders.jar
~~~

`exec` replaces the shell with the JVM so the supervisor tracks the real process. Prefer direct `ExecStart=/usr/bin/java ...` whenever feasible. Never use `nohup`, `&`, or `disown` inside `Type=simple` units to "daemonize" an already-supervised service.

### 8.3. Standalone Tomcat: Run Foreground

Conceptual unit:

~~~ini
[Service]
Type=simple
User=tomcat
WorkingDirectory=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat/orders
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=15s
TimeoutStopSec=60s
~~~

With `catalina.sh run`, Tomcat normally runs foreground via its bootstrap script; still verify **actual `MainPID`, Java process, signals, and shutdown hooks** on your script/version/image. Never pair `catalina.sh start` with `Type=simple` letting the JVM fork away. If `Type=forking`/`PIDFile` is required, test signal delivery, stopping, and cgroups rigorously.

### 8.4. Auto-Restart Policies Cannot Cure Hung Apps

If the Tomcat JVM stays alive while Servlet workers deadlock or Connectors stall, `Restart=on-failure` **never triggers** unless the process exits or a watchdog/failure signal fires. Never enable `WatchdogSec` unless the app sends heartbeats; verify real HTTP liveness and confirm unrecoverability before restarting.

## 9. systemd Graceful Shutdown and Time Budgets

For Spring Boot embedded Tomcat, supported releases offer:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Properly configured, graceful shutdown refuses new requests and lets in-flight requests finish within budget. Still, **it cannot guarantee every connection, WebSocket, background job, or DB transaction finishes cleanly**. Coordinate with upstream LB draining and service termination deadlines.

In the unit:

~~~ini
TimeoutStopSec=50s
KillSignal=SIGTERM
~~~

systemd sends the signal on stop and force-kills if `TimeoutStopSec` expires. Size `TimeoutStopSec` above total required cleanup + margin, without making it infinitely long so deployments cannot hang rollbacks.

### 9.1. Java/Tomcat Lifecycle Hooks

- JVM receives the shutdown signal and triggers shutdown hooks per runtime semantics.
- Spring Boot runs stop lifecycles and closes the application context.
- Embedded Tomcat stops/closes Connectors/Contexts via framework integration.
- Servlet listeners, Spring bean destruction, DataSource pools, and owned executors run teardown.

Never infer exact teardown order from diagrams alone; test your real version with bounded slow requests, stop signals, active sessions, and TLS clients.

### 9.2. Never Use `kill -9` as Routine Stop

`SIGKILL` kills without running Java shutdown hooks; in-flight transactions break, log buffers drop, and local sessions vanish. Reserve it strictly for emergency escalation per runbooks after grace windows expire. **Never confuse planned SIGTERM stops with crashes needing auto-restart.**

## 10. systemd Service Dependencies Are Not Health Dependencies

`After=network-online.target` sets startup order—**it does not prove** databases, DNS, or external APIs are healthy. `Requires=postgresql.service` binds units on the same host manager; it cannot wait for a managed cloud DB.

Instead of letting Java exit repeatedly when the DB blips:

- Configure bounded startup connection retries/backoff **within allowed initialization windows**.
- Set finite startup deadlines so supervisors don't stay blind forever.
- If degraded mode is supported, start listening while reporting readiness false on DB-dependent routes.
- If the DB is a strict prerequisite and startup fails, ensure supervisor restarts have rate limits, clear logs/alerts, and no retry storms.

**Avoid double loops:** service restarting every 10s while a JDBC driver retries endlessly for 15m, a proxy routes to an unready app, and an external watchdog kills the JVM every 30s. Align budgets across every layer.

## 11. Docker Engine: Restart Policies Are Only One Piece of Operations

Docker offers container restart policies:

| Policy | When restarted? | Limitations |
|---|---|---|
| `no` | Never auto-restart | Failures leave container stopped |
| `on-failure` | Container exits with non-zero status | Can set max retries |
| `always` | Restarts on container stop, with special rules for manual stops/daemon starts | Does not verify readiness or fix underlying errors |
| `unless-stopped` | Like `always`, respecting explicit manual stops across lifecycles | Does not cap root-cause retries |

Exact behavior around manual stops, daemon restarts, retry-counter resets, and activation conditions depends on **Docker Engine/runtime version**. Never write runbooks assuming retry counts persist across container recreations.

### 11.1. Bounded Restart Example

~~~bash
# Docker lab use only; loopback port bind, resource limits
docker run --name orders-lab \
  --restart=on-failure:3 \
  --memory=2g \
  --cpus=2 \
  --publish 127.0.0.1:8080:8080 \
  example/orders:1.4.2
~~~

**Illustrative command** for an existing lab image. It caps retries per Docker Engine policy without generating alerts/pages automatically. If `application.yml` is broken, all three runs fail identically.

### 11.2. Dockerfile: Use Exec-Form `ENTRYPOINT`

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY orders.jar /app/orders.jar
EXPOSE 8080
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Simple template assuming the JAR, user, and read/write paths work cleanly. With the JVM as main process, Docker sends stop signals straight to it. **Never launch Java in the shell background or with `nohup`**, as that blocks SIGTERM or tracks the wrong PID.

If a wrapper script is needed:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/orders.jar
~~~

`exec` swaps the shell for the Java process. For multi-process containers, package a verified init/reaper/signal-forwarder instead of expecting a plain shell PID 1 to behave like the JVM.

### 11.3. Docker Exit Codes Are Incomplete Diagnostics

Exit-code-driven restart policies cannot tell:

- Whether a live JVM is deadlocked.
- Whether HTTP readiness passes.
- Whether Tomcat returns 500 on every request.
- How slowly Redis/JDBC pools respond.
- Whether a proxy routes traffic into an unready container.

Handle these with health signals, app metrics, and orchestrators/monitoring capable of reacting appropriately. Never expect restart policies to detect broken APIs.

## 12. Docker `HEALTHCHECK` Does Not Auto-Restart Unhealthy Containers

A Dockerfile can specify:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --start-period=60s \
  --retries=3 CMD /app/check-health
~~~

Requires `/app/check-health` to exist inside the image; **minimal JRE images often omit `curl` and `wget`**. Never copy `curl -f ...` into `HEALTHCHECK` without verifying the binary exists. Failing past `--retries` marks the container **unhealthy**.

**Important:** standard Docker Engine **does not automatically restart containers just because `HEALTHCHECK` turns unhealthy**. `--restart=on-failure` reacts to **process exit**, not health labels. Orchestrators or custom automation may intervene, but never assume Docker Engine does this out of the box.

### 12.1. What Should Health Endpoints Check?

| Health signal | Recommended scope | Consequence on failure |
|---|---|---|
| Startup completion | App bootstrapped, routes/probes live | Exclude from traffic initially |
| Liveness | JVM/app remains runnable and recoverable | Restart **after threshold** |
| Readiness | Instance fit to receive routed traffic | Stop routing traffic temporarily |
| Business SLA | Latency/errors on critical routes | Alert, investigate, scale/roll back |

One `HEALTHCHECK` cannot capture all four meanings. Without readiness-aware routing, health status helps only if external automation reads it.

### 12.2. Inspecting Docker Restart History

In labs, gather:

~~~bash
docker ps --all --no-trunc
docker inspect orders-lab
docker logs --timestamps orders-lab
docker events --since "2026-11-28T20:00:00+07:00"
~~~

Check `.State.ExitCode`, `.State.OOMKilled`, `.RestartCount`, and `.State.Health` when present—without **trusting any single field blindly**: recreating containers resets objects, event history expires, and log drivers rotate. Use centralized logs/metrics for history across deployments.

## 13. Docker Compose and Restart Limits

Illustrative Compose service:

~~~yaml
services:
  orders:
    image: example/orders:1.4.2
    restart: "on-failure:3"
    ports:
      - "127.0.0.1:8080:8080"
    mem_limit: 2g
    cpus: 2.0
    stop_grace_period: 60s
    environment:
      SERVER_PORT: "8080"
~~~

Applies to compatible Compose implementations/versions; Swarm `deploy.restart_policy` and Kubernetes `restartPolicy` follow different semantics. External service managers may also wrap Compose; avoid **two independent supervisors fighting** over deleting/recreating containers.

### 13.1. `depends_on` Does Not Cure Database Outages

Compose `depends_on` orders startup, and newer Compose versions can wait on `service_healthy`. Still:

- Databases can fail **after** the app boots.
- Startup order does not guarantee migrations or schemas finished.
- `depends_on` never replaces connection retries/backoff or runtime health checks.
- App restart policies cannot repair a broken DB.

Avoid infinite DB-wait startup loops that keep the container neither exiting nor ready while operators only see "starting".

### 13.2. When Do Restart Policies Stop?

`on-failure:3` caps retries in compatible Docker/Compose contexts; `unless-stopped` generally retries without cap. In production needing SLOs and canary/rollbacks, **container restart policies never replace** orchestrators, dashboards, alerts, and on-call engineers.

### 13.3. Healthchecks and Permissions

Health commands run inside the container namespace and must be lightweight, self-contained, and free of expensive DB/I/O per poll. Never expose management ports to the Internet just for Docker probes; prefer local commands or internal-only paths/ports.

## 14. Multiple Restart Managers Fighting Over One Failure

Consider a layered stack:

~~~text
host systemd
  -> Docker daemon
      -> orders container
          -> JVM and embedded Tomcat
~~~

If a custom host systemd unit invokes `docker run` and restarts on failure while the container also carries `--restart=always`, both tiers **fight to create, delete, and restart** the container, garbling logs and hiding who triggered recovery.

Better approach:

1. Assign **one orchestration owner** for application container lifecycles.
2. Let Docker restart policies manage standalone Docker containers; let systemd manage the Docker daemon itself without redundant container wrappers.
3. In Kubernetes, let kubelet/controllers manage Pods/containers—never add host cron jobs running `docker restart` or `kubectl delete pod`.
4. Alert on restart reasons, stability, and end-user impact at a unified observability layer.

**Rarely, layered backups make sense**, provided ownership, idempotency, and conflict prevention are crystal clear. Never stack a naive "HTTP != 200 → kill" watchdog atop an active liveness probe doing the same job.

## 15. Why Auto-Restart Never Replaces Rollback

If image `orders:1.4.3` crashes on a missing keystore path, restarting 100 times launches **the identical broken image and config**. Rollback deploys a **known-working version/config**, checking database schema, secrets, session serialization, and traffic routing compatibility.

| Action | What actually changes? |
|---|---|
| Restart process | Process state (heap, threads, caches) resets; image/config unchanged |
| Recreate container from same image | Container object/writable layer/ports reset; image/config essentially unchanged |
| Replace Pod via Deployment | Pod identity/IP changes; template/image may stay identical |
| Roll back deployment | Reverts artifact/config to prior saved revision if supported |
| Fix root cause | Eliminates the code/config/dependency/infra defect |

If a release introduced an incompatible DB migration, rolling back the app will not undo schema changes. If a session store wrote new serialized classes, older app code may fail reading them. Thus **restart, rollback, and recovery** are distinct operational decisions.

## 16. Kubernetes: Deployments, Pods, and Container Restarts

In Kubernetes, **kubelet** monitors and restarts containers on a node per the Pod's `restartPolicy`, while **Deployment/ReplicaSet** maintains desired replica counts and orchestrates rollouts. Never confuse **restarting a container inside a Pod** with a controller **creating a new Pod**.

### 16.1. `RestartPolicy` by Workload Type

| Workload | Common policy | Meaning |
|---|---|---|
| Deployment/ReplicaSet (long-running Tomcat) | `Always` | Pod templates for these controllers require `Always`; kubelet restarts containers |
| DaemonSet/StatefulSet | `Always` | Long-running workloads with controller-specific semantics |
| Job/CronJob | `OnFailure` or `Never` | Job retries/`backoffLimit`/completions follow separate semantics |
| Standalone Pod | `Always`, `OnFailure`, or `Never` | No controller replaces a lost Pod |

**Never set `restartPolicy: OnFailure` in a Deployment** expecting Kubernetes to accept it: Deployment Pod templates mandate `Always`. Nor should you mistake a Job's `backoffLimit` for a Deployment restart cap.

### 16.2. What Is `CrashLoopBackOff`?

`CrashLoopBackOff` is a container **waiting state reason** after repeated startup failures; kubelet pauses with backoff before retrying. It is **not a Pod phase**, nor does it mean Kubernetes hit a hard retry limit and stopped permanently.

Backoff timing and caps depend on kubelet version, feature gates, and cluster config. Avoid hardcoding "always waits 10, 20, 40, ... 300s"; newer Kubernetes versions adjust backoff mechanics. Focus on **restart count, last terminated reason, event timestamps, and the first failure**.

### 16.3. Readiness and Deployment Controllers

An unready Pod is normally excluded from Service routing, yet controllers do not interpret "unready" as "restart Java". A broken Deployment rollout hitting `progressDeadlineSeconds` sets `Progressing=False` with a corresponding reason—**the Deployment controller does not automatically roll back every failure**. CI/CD or operators must handle failed rollouts.

## 17. Kubernetes Probes: Startup, Liveness, and Readiness

Three signals with **distinct semantics**, not duplicate endpoints:

| Probe | Asks | Consequence after threshold failures |
|---|---|---|
| **`startupProbe`** | Has the app booted enough to begin supervision? | Kubelet may restart container |
| **`livenessProbe`** | Can the container/app still run/progress? | Kubelet may restart container |
| **`readinessProbe`** | Should this instance receive traffic right now? | Pod marked unready; **does not restart container** |

With `startupProbe`, Kubernetes holds off liveness and readiness probes until startup passes. This keeps Tomcat safe during 90-second JSP compilation, classpath scanning, WAR loading, or startup tasks without getting killed by a 15-second liveness probe.

### 17.1. Spring Boot Actuator Health Probes Example

A Spring Boot Servlet app with Actuator can configure:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

In compatible Boot versions, probe endpoints appear at `/actuator/health/liveness` and `/actuator/health/readiness`. With `server.servlet.context-path`, `management.server.port`, or custom base paths, **verify the URL on the actual active listener**.

If the management port differs from the app port, management health may report OK while the main Connector/routes are broken; consider **additional probe paths on the main port** (when supported) and audit security/exposure.

### 17.2. Minimal Deployment Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 2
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
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: registry.example.test/orders:1.4.2
          ports:
            - containerPort: 8080
              name: http
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
~~~

**Important manifest notes:**

- Staging example only assuming `/` Context, Actuator dependency, and **verified working probes**; adjust if using an `/orders` prefix.
- `containerPort: 8080` is container metadata, **not an automatic override for `server.port`** in the JVM.
- Approximate startup budget derives from `failureThreshold × periodSeconds`, yet real timing depends on startup, timeouts, and kubelet scheduling; never treat it as millisecond-exact.
- Liveness should not query a database on every probe and restart JVMs over brief DB glitches.
- `limits.memory=2Gi` is not JVM `-Xmx=2Gi`: preserve non-heap/native/thread headroom.
- `replicas: 2` and `maxUnavailable: 0` cannot guarantee availability if both replicas share a failing DB or broken config/image.
- Omits Service, Ingress, SecurityContext, network policies, TLS/secrets, autoscaling, and session stores; incomplete for production.

### 17.3. When Should Readiness Check the Database?

If **every route** fails without the DB, readiness can reflect that. Yet if every replica failing readiness strips the Service of all endpoints, an outage still occurs—surfaced at the routing layer. If read-only/degraded routes remain useful, align readiness with the traffic contract the LB sends.

Never dump Redis/DB/broker/network dependencies into liveness; downstream outages do not turn JVMs into deadlocks. Keep probes free of heavy queries that add load during slowdowns.

### 17.4. Probe HTTP Success Is Not Business SLO

`HTTP 200 /actuator/health/liveness` confirms the liveness endpoint responded—**not p99 latency on `/orders/checkout`**. Monitor request rates, error rates, tail latency, CPU/GC, thread saturation, and JDBC pools. A live process returning 500 on every checkout is still an outage.

## 18. Designing Probes to Prevent False Restart Loops

A classic pitfall: Tomcat takes ~90s to warm up while liveness starts immediately and fails 3 times in 20s, killing the JVM endlessly before it ever becomes ready.

### 18.1. Use `startupProbe` Instead of Just Raising `initialDelay`

`startupProbe` grants an observable startup budget; once it passes, liveness takes over runtime supervision. Avoid dropping `startupProbe` and setting massive `initialDelaySeconds`, as early post-boot deadlocks go undetected for minutes.

### 18.2. Pick `timeout`/`failureThreshold` From Real Data

Example liveness probe:

~~~yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  timeoutSeconds: 2
  periodSeconds: 10
  failureThreshold: 3
~~~

With 2s timeout and 3 failures, multiple checks must fail before restarting, yet **mechanical addition cannot guarantee restart at exactly 30s**. Kubelet scheduling, timeouts, thresholds, and grace periods all play a role. Measure under heavy staging load, GC pauses, and CPU throttling.

### 18.3. Probes Must Never Cause Contention

Avoid endpoints that:

- Run heavy SQL queries or hold DB locks.
- Chain calls to multiple external services.
- Allocate a fresh `HttpSession` per poll.
- Allocate huge objects or trigger full cache warm-ups.
- Write verbose access logs containing tokens or secrets.

If a probe allocates sessions or waits on connection pools, it **worsens the exact overload** it was meant to catch.

### 18.4. Separate Liveness and Readiness in Code

A readiness indicator can mark the app unready while draining for shutdown/rollout while liveness stays true. If the app detects a confirmed unrecoverable internal deadlock, liveness can flip false or the process can exit **under an evidenced procedure**. Never use "DB ping failed" for liveness unless you proved restarting fixes it.

## 19. Kubernetes `CrashLoopBackOff`: Find the Root Error Before the Next Restart

Suppose an operator sees:

~~~text
NAME                    READY   STATUS             RESTARTS
orders-7d8c4b5f9-x1   0/1     CrashLoopBackOff   12
~~~

This `kubectl get pods` output gives no root cause. Inspect **how the container terminated** and **logs from the previous run**, not just `STATUS`.

### 19.1. Investigation Command Sequence

In an authorized namespace/staging, substituting real names:

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod -n <namespace> <pod-name>

# Current container logs (if running)
kubectl logs -n <namespace> <pod-name> -c orders --timestamps

# Prior instance logs of the same container in the Pod (if retained)
kubectl logs -n <namespace> <pod-name> -c orders --previous --timestamps

# Namespace events
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

Never paste verbatim `kubectl describe` or logs containing secrets/tokens, DB URLs, or session cookies into public channels. Ship logs to central storage with retention and access controls.

### 19.2. Fields to Check

Under `containerStatuses`:

- `restartCount`: container restarts recorded on the current Pod.
- `state.waiting.reason`: waiting cause, e.g., `CrashLoopBackOff`.
- `lastState.terminated.reason`: termination reason of the previous run if available.
- `lastState.terminated.exitCode`: container exit code on last termination.
- `lastState.terminated.startedAt`/`finishedAt`: restart timeline.

Events reveal `BackOff`, `Killing`, probe failures, `FailedMount`, image pull issues, or scheduling failures. **`ImagePullBackOff`/`ErrImagePull` differs from `CrashLoopBackOff`**: failing to pull an image due to auth/network is not a Java app starting and crashing.

### 19.3. Limits of `--previous`

`kubectl logs --previous` fetches the prior instance of the **same container inside the same Pod**, while retained by kubelet/runtime. Once a Deployment replaces the Pod with a new name/UID, old Pod logs may be inaccessible that way. Log rotation, node evictions/reboots, and retention also limit recovery.

Production needs centralized logs **independent of container lifecycles**, capturing stdout/stderr with timestamps, instance/Pod UID, image digest, release version, and correlation IDs (never session IDs).

### 19.4. Record State Instead of Merely Counting Restarts

Example incident record:

~~~text
Incident window: 2026-11-28 20:00–20:15 +07
Workload: deployment/orders, namespace staging
Pod UID: (read from Pod metadata)
Container: orders
Image digest: (read from actual workload)
Last terminated reason: OOMKilled
Exit code: 137
Restarts observed: 12
Evidence: container memory usage crossed limit before kill
Hypothesis: native/heap memory pressure; investigate allocation and limits
~~~

This is an **example format**, not a real incident report. In production, verify every field from live sources rather than guessing image versions/UIDs from screenshots.

## 20. Kubernetes Termination: Graceful Means More Than SIGTERM

On Pod delete/rollout:

~~~mermaid
sequenceDiagram
    participant K as Kubernetes control plane
    participant P as Pod / kubelet
    participant L as Service routing / ingress
    participant J as JVM / Tomcat
    K->>P: Pod deletion begins, grace window starts
    P->>L: Endpoint becomes terminating / not ready
    Note over L,P: Endpoint propagation is not instantaneous
    P->>J: preStop hook (if configured)
    P->>J: SIGTERM (after hook or according to runtime lifecycle)
    J->>J: Stop accepting new work / close contexts
    J->>J: Finish bounded in-flight requests
    J-->>P: Process exits
    Note over P,J: If deadline expires, force termination may occur
~~~

Illustrative sequence: endpoint conditions, `preStop`, signal delivery, and sidecars vary by Kubernetes version/setup. **Never assume Service/Ingress stops routing instantaneously** when termination begins.

### 20.1. `terminationGracePeriodSeconds` Is a Shared Budget

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

The grace clock starts when termination starts, **covering `preStop`** if configured—not "60 extra seconds after `preStop`". If `preStop` takes 45s and graceful JVM shutdown needs 30s, the budget runs short and kubelet force-kills on expiry.

### 20.2. `preStop` Is Not a Magical Sleep

Some deployments configure:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 5"]
~~~

This **illustrative mechanism** has caveats: the image might lack `/bin/sh`/`sleep`, the hook consumes grace budget, fixed sleeps do not prove ingress drained, and identical sleeps across replicas lengthen rollouts. Prefer **verified readiness/draining** and add delays only with evidence that propagation requires padding.

### 20.3. JVM SIGTERM and Tomcat Shutdown

With Spring Boot graceful shutdown:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Align Pod grace, proxy/DB timeouts, and active request durations. For standalone Tomcat via `catalina.sh run`, confirm the JVM receives the signal and stops Context listeners/executors cleanly rather than trusting arbitrary wrapper scripts.

If Spring Boot receives SIGTERM while still starting up, it may be running DB migrations or init tasks. Test interrupted startups, graceful stops under active traffic, and background jobs to confirm zero duplicate writes.

### 20.4. `Readiness=false` During Draining

Before the JVM closes Connectors, apps/orchestrators mark the instance unready so Services exclude it. Because LB updates lag and existing connections persist, pair **timeouts + draining + graceful termination** rather than flipping readiness and killing immediately.

### 20.5. Termination Differs from Unexpected Crashes

During normal rollouts, Pod termination and container exits are expected. Alerting must distinguish:

- Planned rollouts, node drains, scale-downs.
- Liveness-triggered restarts, `OOMKilled`.
- Pod evictions or node failures.
- Unexpected JVM exits from config/app bugs.

Firing critical crash pages on every normal rollout causes alert fatigue.

## 21. Deployment Rollout, Readiness, and Rollback

In Deployments, `RollingUpdate`, `maxSurge`, `maxUnavailable`, and readiness govern replica replacement. For instance, two replicas with `maxSurge: 1`, `maxUnavailable: 0` spins up a new Pod while maintaining availability per controller rules—though it cannot prevent downtime if a shared DB/dependency fails.

### 21.1. What Does Restart Policy Do When a New Release Crashes?

Suppose version `1.4.3` has a broken config exiting with code 1:

~~~text
Existing Pods: orders:1.4.2 -> Ready
New Pod:       orders:1.4.3 -> CrashLoopBackOff
~~~

Kubelet keeps retrying **the broken image `1.4.3`**. The Deployment waits on readiness and eventually marks the rollout stalled. **It does not auto-revert to `1.4.2` just because the container crashed.** CI/CD or operators must detect failure and roll back or fix the config.

### 21.2. Monitoring Rollouts Safely

~~~bash
kubectl rollout status deployment/orders -n <namespace>
kubectl rollout history deployment/orders -n <namespace>
kubectl describe deployment orders -n <namespace>
~~~

During real incidents, run `kubectl rollout undo` per approved playbooks **only after checking revisions, data/schema compatibility, and blast radius**. Never blindly roll back incompatible DB/session migrations.

### 21.3. `progressDeadlineSeconds` Does Not Auto-Fix Incidents

`progressDeadlineSeconds` flags stalled rollouts per Deployment controller rules—it does not mean "after 600s Kubernetes safely rolls itself back". CI/CD pipelines must watch status, alert, halt rollout, and execute approved human/policy decisions.

### 21.4. `PodDisruptionBudget` and Node Availability

`PodDisruptionBudget` protects against **voluntary disruptions** like node drains. It does not block node crashes, OOMs, liveness kills, or app crashes, nor replace readiness/graceful shutdown.

If every replica fails readiness on a DB outage, PDB cannot "heal" the DB. If `maxUnavailable: 0` cannot schedule a surge Pod due to full cluster resources, rollouts stall; monitor scheduler events and capacity.

## 22. Kubernetes Restarts Are Not Comprehensive Telemetry

A metric like:

~~~text
kube_pod_container_status_restarts_total{namespace="prod",container="orders"}
~~~

is helpful when kube-state-metrics/Prometheus is deployed. Exact names, labels, and presence depend on exporter versions; **never assume Pod-scoped counters persist indefinitely** across Pod deletion/recreation.

Minimum telemetry:

| Signal | Meaning | Possible source |
|---|---|---|
| Restarts per container & window | Detect bursts/crash loops | kube-state-metrics or platform metrics |
| Last termination reason/code | Separate `OOMKilled`, Error, Completed, signals | Pod status/events |
| Ready vs. desired replicas | Current serving capacity | Deployment/Service/Pod conditions |
| Probe failures | Bad probe config vs. real app fault? | Kubelet events/probe metrics |
| Rollout progress | Progressing vs. stalled release | Deployment conditions/CI |
| Request errors/p95/p99 | User impact | Ingress + app metrics |
| JVM heap/GC/native memory | OOM and memory pressure | Micrometer/JMX/OS/cgroup |
| Crash fingerprint | Same exception/config line repeating? | Centralized logs/traces |
| Post-restart stability | Did recovery hold? | Uptime, error window, readiness duration |

### 22.1. Never Substitute Total Restart Count for Availability SLOs

A service with 0 restarts and 100% errors is **down**. A service with 1 planned rolling restart and 0% user errors is **healthy**. Combine crash frequency/reasons with **end-user impact**.

### 22.2. Do Not Look Only at Current State

When a controller replaces a Pod, the new Pod starts at `restartCount=0`. Dashboards showing only current Pod counters miss prior Pod crashes. Use time-window histories, deployment revisions, image digests, and centralized event/log stores.

### 22.3. Catching Loops Even When Services Briefly Hit Ready

A process may pass Ready in 10 seconds and crash every 30 seconds. Snapshot dashboards occasionally catch it green. Alert on restart rates, mean time between failures, uptime distributions, and error spikes across state transitions.

## 23. Standalone Tomcat: One Broken WAR Does Not Always Kill the JVM

Standalone Tomcat can serve **multiple WARs in one JVM**. If `orders.war` fails `ServletContextListener` init and its Context fails to start, the Tomcat Server/Connector can stay up serving sibling Contexts normally.

~~~text
One Tomcat JVM
  Connector :8080      -> accepting TCP requests
  Context /catalog     -> running
  Context /orders      -> failed to start
  Context /reports     -> running
~~~

A supervisor watching **process exits** takes no action while the JVM stays alive; a liveness probe checking `/` or TCP ports reports healthy even though `/orders` is completely broken.

### 23.1. Web Application-Level Observability

- Watch startup logs/`LifecycleException` and Context states.
- Probe HTTP routes/readiness of the **exact app**.
- Use JMX/Manager Context states securely if enabled.
- Distinguish 404 from an undeployed Context vs. 404 from a missing route.
- Inspect JDBC/JNDI/ClassLoader/Servlet API errors for the exact WAR.

**Never restart the entire JVM blindly to cure one failed Context.** If the WAR/config is broken, restarting fails identically while disrupting healthy WARs. Fix the artifact/Context resource or roll back that deployment first.

### 23.2. Repeated WAR Redeploy Loops Differ from Process Crash Loops

Automation continuously undeploying/redeploying a WAR on failed health routes creates a **redeploy loop** even when the Tomcat JVM never exits:

- Accumulating classloader, Metaspace, and `ThreadLocal`/resource leaks.
- Restarting/overlapping background tasks.
- Burning CPU/startup time on JSP/annotation scanning.
- Interrupting connections and sessions.

**Control redeploy loops too**, even with systemd `NRestarts=0` or Kubernetes `restartCount=0`. Log a deployment attempt ID and cap automatic redeploy attempts.

### 23.3. Embedded Tomcat: Application Startup Failures

In Spring Boot embedded Tomcat, an ApplicationContext error, port bind failure, Bean init failure, JNDI error, or bad TLS keystore normally **exits the whole JVM** before readiness. That differs from one failing WAR in multi-WAR standalone Tomcat; tailor policies to **blast radius**.

## 24. Root Errors That Kill Tomcat or Keep It Unready

| Log/event signature | Possible cause | Does restarting help? |
|---|---|---|
| `BindException: Address already in use` | Port already bound by another process | Not until conflict is resolved |
| `FileNotFoundException` on keystore | Missing volume/secret/path or permissions | No if manifest is permanently wrong |
| `UnrecoverableKeyException` / SSL setup failure | Bad password/key/certificate config | No; fix secret/cert |
| `ClassNotFoundException` / `NoClassDefFoundError` | Build, classloader, incompatible dependencies | Usually no; rebuild/roll back |
| `NoSuchMethodError` | JAR/Servlet API version conflict | No; align dependencies |
| `CannotGetJdbcConnectionException` on startup | DB unready, bad secret, exhausted connections | Possibly transient; classify first |
| `OutOfMemoryError: Java heap space` | Leak, oversized live set, heap too small | Temporary only; fix leak/sizing |
| `OutOfMemoryError: Metaspace` | Classloader leak/metadata pressure | May mask leak across redeploys |
| `unable to create native thread` | Native memory/thread limits | Restarting doesn't fix concurrency explosion |
| Container `OOMKilled` | Exceeded cgroup/OS memory limit | Repeats unless load or config changes |
| `Killed`/exit 137 | SIGKILL or OOM | Must verify reason/events |
| Exit 143 | Usually SIGTERM per convention | May be normal stop/rollout |
| Probe `connection refused` | App hasn't bound, wrong port/path, exited | Separate startup vs. runtime |
| Probe `HTTP 503` | App intentionally reports unavailable/`readiness=false` | Readiness ≠ liveness |
| No deployment progress | New replicas unready, scheduling/capacity | Roll back/fix config, don't just restart |

### 24.1. What Do Exit Codes 137 and 143 Mean?

On many shells/container runtimes, `128 + signal number` yields 137 (`SIGKILL (9)`) and 143 (`SIGTERM (15)`). Yet **exit code alone never proves the final cause**. For 137, verify container/Pod `OOMKilled`, kernel OOM events, or operator kills. For 143, check deployment/stop events, termination grace, and app logs.

### 24.2. File/Secret Errors Must Be Fixed at the Source

A missing `/run/secrets/server.p12` will not vanish after restarting; check Secret/volume bindings, certificate validity, filesystem permissions, config properties, and image versions. After fixing source configs, roll out with readiness/canary checks rather than bumping restart frequency.

### 24.3. Classify Timing on DB Connection Failures

If the DB drops for 5 seconds during app boot, bounded startup retries with backoff make sense. If a mis-rotated password fails authentication on every attempt, endless restarts just spam invalid logins. Inspect SQLState/driver errors and DB server metrics while keeping secrets out of logs.

## 25. Java `OutOfMemoryError` and `OOMKilled`: Two Diagnostic Paths

### 25.1. Java Heap OOM

The JVM may throw:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

Some Java OOMEs do not exit the process immediately, leaving the service degraded or failing repeatedly. Where unrecoverable post-OOM, consider JVM flags (when supported by JDK):

~~~text
-XX:+ExitOnOutOfMemoryError
~~~

Per JDK/GC semantics, this exits the JVM on OOME so supervisors restart a clean process. Still, **it never fixes memory leaks**, and tight crash loops erase crash evidence unless safe logs/diagnostics persist.

### 25.2. Heap Dumps: Only With Secure Workflows

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
~~~

Prerequisites:

- Adequate disk capacity, permissions, retention/access controls, and encryption where needed.
- Recognize dumps contain session data, secrets, request payloads, and credentials.
- Never place heap dumps or GC logs in webroots or public volumes.
- Never fill disks with unbounded dumps inside crash loops.

On sudden OS/cgroup memory kills, **the JVM may not have time to write a heap dump**; retain container/OOM events and pre-kill metrics.

### 25.3. Container `OOMKilled` Differs from Java OOME

Tomcat uses heap **plus** Metaspace, direct buffers, code cache, thread stacks, and JNI/native memory. With a 2 GiB limit and `-Xmx=1.9g`, native headroom runs out early, causing kubelet/Docker `OOMKilled` before Java heap fills.

Inspect:

- Process RSS/container memory usage before kill.
- Java heap used/committed/max and GC pauses.
- Thread counts/stack memory, direct buffers, and Metaspace.
- JVM flags, cgroup quotas/limits, and container restart events.
- Native Memory Tracking (if enabled) or authorized OS profiling.

Never raise `-Xmx` when `OOMKilled` stems from **native memory**; that kills the container faster. Size total memory with margin across the entire process.

### 25.4. CPU Throttling Can Trigger False "Health Failures"

Heavy CPU cgroup throttling or long GC pauses can cause liveness HTTP checks to miss `timeoutSeconds=1`, triggering kubelet restarts; fresh JVM warm-up burns even more CPU, sustaining a loop. Inspect CPU quotas, throttling, GC, Tomcat busy threads, and probe timeouts before assuming JVM deadlock.

Tune CPU/memory budgets and SLOs rather than pushing `failureThreshold` to infinity to hide overload.

## 26. Clean Shutdown Prevents Secondary Restarts

Safe restarts start with **how the previous run stopped**. Force-killing a JVM mid-transaction leaves subsequent runs dealing with data recovery, stale locks, or business inconsistencies.

### 26.1. Resources to Stop in Order

| Component | Required action | Risk if skipped |
|---|---|---|
| HTTP Connector | Stop accepting new requests / drain if supported | Client 502/503/connection resets |
| In-flight requests | Finish within budget | Uncertain business side effects |
| `ServletContextListener` | Clean up owned resources | Thread/ClassLoader leaks on redeploy |
| `ScheduledExecutorService` | Shutdown, await, controlled interrupt | Duplicate task execution after restart |
| JDBC DataSource pool | Close connections on owner lifecycle stop | DB connection churn/leaks |
| HTTP client pools | Release connections and resources | Native/socket leaks |
| Message consumers | Pause intake, ack/nack cleanly | Duplicate/dropped processing |
| Session store | Flush/cancel per consistency contract | Lost logins/shopping carts |
| Logging/tracing | Bounded flush without hanging stop | Lost incident evidence |

### 26.2. Listener Cleanup Example

~~~java
package com.example.orders.lifecycle;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public final class BackgroundWorkLifecycle
        implements ServletContextListener {
    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        // Register periodic tasks only if the application owns them.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) {
            return;
        }
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException exception) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Targets matching Jakarta Servlet versions as a lifecycle example. **Never shut down shared Tomcat executors or container-owned JNDI DataSources.** In Spring Boot, use `@PreDestroy`, `DisposableBean`, or framework lifecycle APIs for managed Beans to prevent double-closes.

### 26.3. Restart Policies Do Not Guarantee Exactly-Once Execution

If a request writes an order to the DB and loses its response when the JVM restarts, client retries can place a second order. Enforce **idempotency keys, transaction boundaries, deduplication**, or reconciliation. Restarts never provide exactly-once delivery for HTTP, queues, or scheduled jobs.

### 26.4. Background Jobs Across Multiple Replicas

In a 3-replica Deployment, each Tomcat boots its own scheduler. If a task must run on only one worker, use leader election, an external scheduler, or a leased/fenced distributed lock—never assume restart policies keep only one cron running.

## 27. Preserve Evidence of the First Crash

**The first failure normally holds far more diagnostic value than the 30th.** Across crash loops, secondary symptoms flood logs: upstream pool timeouts, socket resets, duplicate startup migrations, and disks filling with logs/dumps. Capture early evidence so you never mistake consequences for root causes.

### 27.1. Minimum Event Fields

| Field | Purpose | Notes |
|---|---|---|
| Service/deployment name | Identify workload | Never use usernames as service names |
| Host/node, Pod UID, container ID | Pin restart to real instance | Identities change on recreation |
| Image digest / JAR build version | Identify running code/config | Tags may be mutable |
| Process start/end timestamps | Measure uptime, timeline | Sync timezone/clocks |
| Exit status, signal, reason | Classify failure modes | Never infer solely from 137/143 |
| Restart source | systemd/Docker/kubelet/operator | Identify who initiated restart |
| First error/exception signature | Spot recurring causes | Exclude sensitive credentials/messages |
| Pre-exit resource metrics | CPU, RSS, heap, OOM, disk | Requires out-of-process exporters |
| Probe failures | Timeouts/statuses and probe paths | Separate liveness/readiness |
| Release/deploy events | Catch regressions/rollouts | Correlation is not always causation |
| User impact | Error rate, p99, failed requests | Matters more than "up" vs. "down" |

### 27.2. Logs Outside Process Lifecycles

Ship `stdout`/`stderr` to journald or managed container log collectors. In Kubernetes, retain centralized logs/events with rich labels to query **vanished Pods post-rollout**. Keeping only one local container's logs leaves `kubectl logs --previous` helpless after multi-restart loops or Pod recreation.

Logs should include timestamps and severity:

~~~text
2026-11-28T13:01:00Z INFO  service=orders version=1.4.3 starting
2026-11-28T13:01:02Z ERROR service=orders failure=TLS_KEYSTORE_MISSING
2026-11-28T13:01:03Z WARN  service=orders terminating, startup unsuccessful
~~~

Illustrative format only. Exclude keystore passwords, secret values, credential-bearing DB URLs, and session cookies. Even without structured JSON, ensure the **first exception** and cause chain remain preserved.

### 27.3. JVM Fatal Error and GC Logs

On compatible HotSpot/JDK releases, consider:

~~~text
-XX:ErrorFile=/secure/diagnostics/hs_err_pid%p.log
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

`-Xlog` applies to JDK 9+; JDK 8 uses different GC logging flags. `hs_err_pid` covers native JVM fatal crashes, **not ordinary Java exceptions**, and is not guaranteed before OS SIGKILL. Use bounded writable volumes, tight permissions, and rotation so crash loops never exhaust disks.

### 27.4. JFR/Heap Dumps and Sensitivity

Java Flight Recorder reveals CPU/allocation/GC/thread behavior prior to crashes when active and persisted; heap dumps expose retained objects on Java OOME. **Never run full heap dumps automatically on every restart**: dumps fill disks, prolong outages, and leak PII/secrets.

When collecting JFR:

~~~bash
jcmd <PID> JFR.check
jcmd <PID> JFR.start name=incident settings=default duration=120s \
  filename=/secure/diagnostics/orders-incident.jfr
~~~

Run only while alive, authorized, and within approved windows. `settings=default`/`profile`, event support, and overhead vary by JDK; `OOMKilled` containers may fail to flush recordings. Keep artifacts out of unauthorized systems.

### 27.5. Never Wipe Clues During Recovery

Running `docker rm`, `kubectl delete pod`, `systemctl reset-failed`, wiping PVs, or rotating logs manually can destroy current metadata. Restore critical SLOs first during outages, yet **when safe before mutating**, snapshot at least image digest, Pod UID, last terminated state, events, logs, and metrics in secured storage.

## 28. Restart Counters, Alerts, and Stop Conditions

Track **not just single crashes**, but restart counts, loop rates, crash fingerprints, and **whether recovery holds sustainably**.

### 28.1. Example Observation Policy

| Signal | Suggested response |
|---|---|
| 1 unexpected restart with stable recovery | Log event, watch for recurrence |
| 3 restarts in 10 minutes | Warning alert, inspect first failure |
| 5 restarts in 5 minutes + 0 Ready replicas | Critical page, freeze rollout / consider rollback |
| systemd `start-limit-hit` | Service failed; requires diagnosis and manual intervention |
| Prolonged `CrashLoopBackOff` | Kubelet backing off; alert and investigate |
| Repeated `OOMKilled` | Prioritize memory incident, resources/heap/live-set |
| Repeated probe kills + high CPU throttling | Check health budget and CPU capacity |
| Readiness fails on DB outage, JVM alive | Investigate dependency; never kill healthy JVMs |
| Restarts rise yet p99/5xx stay degraded | Do not mark recovered |

Numbers are **rule design examples**; tailor them to RTO/RPO/SLO, replica counts, startup durations, criticality, and failover tolerance. Never wait for 5 restarts if a single `OOMKilled` already dropped critical data.

### 28.2. Illustrative Prometheus Alert

Assuming kube-state-metrics exports:

~~~promql
increase(kube_pod_container_status_restarts_total{
  namespace="prod", container="orders"
}[10m]) >= 3
~~~

This illustrates a **per-Pod/container series expression**, not a finished alert rule. Recreated Pods reset series counters; production alerts require aggregation, stable labels, routing, and Ready-replica/Deployment conditions. Never treat this query alone as proof the whole service is down.

### 28.3. Fingerprinting to Avoid Infinite Alert Spam

Example errors:

~~~text
IllegalStateException: TLS keystore missing
IllegalStateException: TLS keystore missing
IllegalStateException: TLS keystore missing
~~~

Monitoring pipelines can group by sanitized exception type + stable cause code + release version, maintaining **first seen / last seen / count**. Never fingerprint raw exception messages containing DB secrets, user inputs, or dynamic timestamps.

Never "deduplicate = silence everything after alert one": persistent outages still require escalation once budgets or SLOs breach. Deduplication gives responders **one evolving incident view** instead of thousands of noisy pages.

### 28.4. Distinguish Planned vs. Unplanned Alerts

Planned rollouts and scale-downs carry timelines and release markers. Unplanned `OOMKilled`, liveness kills, and crashes carry higher severity. Suppress noisy restart notifications during real maintenance windows without muting user-impact alerts if deploys trigger 5xx/latency spikes.

### 28.5. No "Stop Retries" Switch in Kubernetes Deployments

Do not expect systemd `StartLimitBurst` semantics inside kubelet. Kubernetes keeps retrying containers with backoff under desired-state controllers. Halt prolonged loops via **rollout gates, alerts, rollbacks/manual fixes, traffic shifting, or authorized version/config changes**. Keep a crashlooping Pod around briefly in staging for diagnostics, never treating backoff as an end-state recovery strategy.

## 29. Act by Root Cause Rather Than Restart Count

~~~mermaid
flowchart TD
    START[Repeated restarts or unavailable Tomcat] --> WHY{Reason and first failure}
    WHY -->|Bad config or missing secret| CONF[Fix source configuration / rollback release]
    WHY -->|OOMKilled / OOME| MEM[Investigate memory, heap, RSS and leaks]
    WHY -->|Probe failure| PROBE[Separate readiness from liveness, verify endpoint]
    WHY -->|Temporary dependency outage| DEP[Bounded retry, readiness, dependency recovery]
    WHY -->|Port bind or permission| PORT[Resolve listener/file rights]
    WHY -->|Clean operator stop| PLAN[Expected lifecycle: no incident retry]
    WHY -->|Unknown fatal signal| DIAG[Preserve evidence, JVM/OS diagnostics]
    CONF --> VERIFY[Staging/canary and readiness verification]
    MEM --> VERIFY
    PROBE --> VERIFY
    DEP --> VERIFY
    PORT --> VERIFY
    DIAG --> VERIFY
    VERIFY --> SLO{Errors and latency recovered?}
    SLO -->|Yes| MON[Monitor recurrence]
    SLO -->|No| ESC[Escalate, rollback/further diagnosis]
~~~

This flowchart models a **decision process**, not an automated cluster bot. For unknown faults, balance evidence capture against user impact—never delay restoring service merely waiting on a heap dump.

### 29.1. Tempting Decisions That Backfire

| Observation | Hasty mistake | Better move |
|---|---|---|
| `CrashLoopBackOff` post-deploy | Raise liveness `failureThreshold` | Read previous logs; check image/config |
| DB out for 30s | Kill all Java processes | Use readiness/degraded mode; wait per policy |
| `OOMKilled` | Raise `-Xmx` close to limit | Measure RSS/native/heap; fix leaks and leave margin |
| 502 post-rollout | Restart more replicas | Check readiness, wrong Context path, ingress routes |
| One WAR broken in multi-WAR setup | Restart whole standalone Tomcat | Inspect Context/roll back that WAR |
| Container misses SIGTERM | Raise `terminationGracePeriodSeconds` infinitely | Fix PID 1/`exec`/signal forwarding |
| Hung app with live PID | Set `Restart=always` | Add reliable liveness detector/watchdog |
| 1 restart then recovered | Ignore completely | Log history and watch for recurrence |

## 30. Infrastructure Resources and Indirect Loops

### 30.1. Crash Loops Trigger Connection Storms

Every Tomcat start recreates JNDI DataSource/HikariCP pools, Redis clients, HTTP pools, and caches. Many replicas restarting together after an outage unleash a connection burst that knocks the recovering service back down.

Mitigations:

- Size max pool sizes against **total replica count**, including rollout surges.
- Enforce bounded retries/connection timeouts in apps.
- Enable controlled warm-up/slow-start traffic if proxies support it.
- Use jitter/backoff where supported by orchestrators/libraries.
- Rate-limit load tests and stagger replica retry timings.

### 30.2. Autoscaling Cannot Cure Every Crash Loop

HPA scales Pods on CPU/metrics, yet if every Pod uses the same broken keystore or incompatible image, adding replicas multiplies crash loops. For request-triggered OOM leaks, scaling briefly spreads load without fixing the leak.

### 30.3. Disk Pressure from Diagnostics

GC logs, JFR files, heap dumps, and access logs need retention/rotation. If each OOM dumps 1–2 GiB onto a 5 GiB volume, three crashes fill the disk and break subsequent startups with `No space left on device`. **Budget diagnostic storage** and keep dump paths off critical DB/app filesystems.

### 30.4. Session State and Restart Frequency

Local Tomcat `HttpSession` does not replicate automatically across replicas; restarts drop unpersisted sessions. Sticky routing logs users out when their pinned node restarts. When sessions must survive node replacements, use external session stores (e.g., Spring Session/Redis) or stateless designs while evaluating serialization, TTLs, and security.

## 31. Six Operational Case Studies to Practice Analysis

### 31.1. Case A — Missing TLS Keystore After Release

Hypothetical:

~~~text
Deployment: orders:1.4.3
Startup log: FileNotFoundException: /run/secrets/server.p12
Exit code: 1
Kubernetes: CrashLoopBackOff; 7 restarts
Previous version: orders:1.4.2 Ready
~~~

**Analysis:** likely broken Secret mount/path, permissions, or updated property reference. Kubelet keeps retrying the identical broken image/config.

**Proper workflow:** preserve first log and deploy diff, check Secret path/ownership, freeze rollout, fix manifest or roll back safely. Never raise probe `failureThreshold` or Java heap to hide it. Post-fix, test TLS handshakes and readiness on the right port.

### 31.2. Case B — Brief DB Outage Sparks Continuous Liveness Restarts

Hypothetical:

~~~text
Database unavailable for 40 seconds
Tomcat process remains alive
GET /health/db returns HTTP 503
Liveness probe uses /health/db
Kubelet restarts containers before database recovers
~~~

**Analysis:** coupling liveness tightly to the DB turns an upstream blip into JVM restarts, repeating warm-ups and connection storms.

**Proper workflow:** keep liveness lightweight and decoupled from DB outages when the app can self-recover; let readiness enforce traffic policy with bounded DB retries. Post-fix, test mocked dependency failures in staging: readiness flips false, liveness stays true, `restartCount` stays zero.

### 31.3. Case C — JVM `OOMKilled` Minutes Under Load

Hypothetical:

~~~text
Container limit: 1024 MiB
JVM max heap:    950 MiB
Process RSS:     rises toward limit
Pod reason:      OOMKilled
Java heap log:   no Java heap space OOME
~~~

**Analysis:** non-heap/native overhead pushes the process past the cgroup limit before heap OOMEs. Restarts temporarily reset memory until load repeats the crash.

**Proper workflow:** inspect RSS, native/Metaspace/direct buffers, live threads, and heap sizing; cut memory pressure or adjust limits with headroom. Keep GC logs and OOM events. Never push `-Xmx` closer to 1024 MiB.

### 31.4. Case D — Insufficient `startupProbe` Budget

Hypothetical:

~~~text
Tomcat + WAR startup: 100 seconds
Configured startup window: about 30 seconds
Application becomes Ready after 100 seconds if not killed
Kubelet restarts container after startupProbe fails
~~~

**Analysis:** probe budget is shorter than actual startup latency. The healthy process gets killed every 30s, looking like a crash loop.

**Proper workflow:** measure startup duration percentiles, GC/JIT, classloading, and DB migrations; size `startupProbe` budgets and optimize slow boot steps with evidence. Never delete liveness forever or set arbitrary 30-minute delays.

### 31.5. Case E — Erratic systemd Stop/Start from Wrapper

Hypothetical:

~~~text
Unit Type=simple
ExecStart=/bin/sh -c 'java -jar orders.jar &'
Systemd MainPID exits quickly
JVM still owns port 8080
Next restart fails: Address already in use
~~~

**Analysis:** supervisor tracks the exiting shell wrapper, leaving the JVM orphaned and blocking subsequent port binds.

**Proper workflow:** run Java foreground directly or via an `exec` wrapper, verify `MainPID` and SIGTERM, test in staging, and confirm `systemctl stop` closes listeners cleanly. Never work around it by rotating ports or putting `kill -9` in the unit.

### 31.6. Case F — Multi-WAR Tomcat Has One Failing Context

Hypothetical:

~~~text
Tomcat standalone JVM: healthy
Catalog Context: Ready
Orders Context: FAILED
Reports Context: Ready
Systemd NRestarts: 0
Orders HTTP routes: 404 / unavailable
~~~

**Analysis:** the JVM never exited, so auto-restart never fired. The bug is Context deployment, not process lifecycle.

**Proper workflow:** check `orders.war` logs, JNDI, ClassLoader, WebListener, and Servlet API mismatches. Roll back that WAR or fix Context config without blindly restarting the entire JVM and disrupting Catalog/Reports.

## 32. Bounded Staging Practice Exercises

Run every exercise in **isolated, authorized labs/staging with clear stop conditions**—never production traffic or real secrets. Focus on **observation** and **decision-making**, never exhausting shared cluster CPU/RAM.

### Exercise 1 — systemd Restart Limit

Create a dedicated lab unit running a tiny test service configured to exit 1, with low budgets for `Restart=on-failure`, `RestartSec`, and `StartLimit*`. Watch journald and unit status past the limit.

Answer:

1. How many attempts does your systemd version allow?
2. What does the **first** log line show?
3. After hitting the limit, does it keep retrying or remain failed?
4. What does `systemctl reset-failed` change, and why isn't it a fix?

Never use a production Tomcat service for this test.

### Exercise 2 — Docker `HEALTHCHECK` vs. Process Exit

On a lab image, add an HTTP health endpoint temporarily returning 503 while the JVM stays alive. Watch Docker `.State.Health.Status` and `.RestartCount` using `HEALTHCHECK` + `--restart=on-failure:3`.

**Expected conclusion:** Docker Engine marks the container unhealthy **without** restarting while the process stays running. Then trigger an exit-1 crash and compare events.

### Exercise 3 — Kubernetes Readiness vs. Liveness

With a Spring Boot Actuator lab app, flip readiness false while keeping liveness true without touching a real DB. Observe:

~~~bash
kubectl get pods -n <namespace> -w
kubectl describe pod -n <namespace> <pod-name>
kubectl get endpointslices -n <namespace>
~~~

Filter EndpointSlices by Service/labels in real clusters as RBAC permits. Confirm readiness drops while `restartCount` stays flat. Never fail readiness across all production replicas to test.

### Exercise 4 — `startupProbe` and Warm-Up

In a lab, add a bounded startup delay or small bootstrap step; set the startup budget below actual duration to observe timeout restarts. Then set an adequate budget and confirm Ready status. Never use unbounded sleeps or non-idempotent DB startup jobs.

### Exercise 5 — Graceful Shutdown

Add an endpoint responding after a bounded delay; send a request, then trigger rolling termination with matching `terminationGracePeriodSeconds` and Spring Boot graceful shutdown. Observe request status, readiness transitions, proxy resets, shutdown duration, and remaining background jobs.

Never use non-idempotent DB writes in test endpoints. Cap concurrency to avoid impacting shared environments.

### Exercise 6 — Logs from Previous Instances

In a lab Pod, trigger a reproducible startup failure such as a missing **dummy file (never a real secret)**. After container restart, compare `kubectl logs --previous`, `describe`, and central logs. Then recreate the Pod (per lab workflow) and observe why old Pod names lose direct log access.

### Exercise 7 — Canary Rollback

Deploy a staging Deployment with two revisions: healthy A and broken-config B on canary only. Inspect rollout status/progress conditions, Ready replicas, and Pod restart reasons. Confirm **Kubernetes does not auto-rollback on `CrashLoopBackOff`**, then roll back via authorized CI/CD procedures.

### Exercise 8 — Distinguishing OOM Symptoms

Never run destructive OOM stress tests on shared clusters. Using **simulated logs/metrics** or a tightly bounded lab machine, compare:

~~~text
Scenario 1: Java heap OOME, JVM error message present
Scenario 2: Container OOMKilled, no Java heap OOME
Scenario 3: Native thread creation failure
~~~

For each, list evidence sources, restart mechanics, and what **not** to change immediately.

### Exercise 9 — Session Continuity

In staging, create a dummy session on Tomcat A, replace/restart A, then route through B. Contrast local sticky sessions against shared session stores. Check in-flight requests across graceful shutdown and acceptable session-loss boundaries.

### Exercise 10 — Failure Fingerprints and Alerts

Simulate events containing repeated `TLS_KEYSTORE_MISSING`, one `OOMKilled`, and one planned rolling restart. Group by cause code, version, and time window; pick warning/critical thresholds ensuring harmless planned restarts don't page while error-spiking deploys do.

### Exercise 11 — Systemd vs. Docker vs. Kubernetes

Given the same exit code 1:

| Environment | Retry mechanism | How to see budget / limit exceeded? |
|---|---|---|
| systemd | `Restart=on-failure`, `RestartSec`, `StartLimit*` | `systemctl status` + journal |
| Docker Engine | `--restart=on-failure:N` | `docker inspect` + logs/events |
| Kubernetes Deployment | Pod `Always` + kubelet backoff | Pod status/describe/events/logs, rollout conditions |

Explain why no single restart config transfers verbatim across all three, and how to unify observability under **one service SLO + alert policy**.

## 33. Production Runbook: Continuously Restarting Tomcat

This runbook **reduces user impact while preserving root-cause evidence**. Mutating actions—rollbacks, scaling, deleting Pods, editing Secrets, or changing systemd units—require organizational authorization and incident procedures.

### 33.1. Step 1 — Scope the Incident

Record:

- Service/app name, URL/route, production environment.
- Deployment style: external Tomcat/systemd, Docker/Compose, or Kubernetes.
- Ready/desired replicas, port/Context path, ingress, and dependencies.
- Start timestamp, recent deployments, config edits, or secret rotations.
- RPS, error rate, p95/p99, timeouts, and customer impact.
- Whether one instance or all nodes are affected.

**Never start with "restart the whole cluster".** A single broken WAR on shared Tomcat may have narrower blast radius; if a DB is down for all apps, restarting the cluster worsens load.

### 33.2. Step 2 — Separate Process Crash, Probe Failure, and Readiness

| Observation | Triage step |
|---|---|
| JVM process exited | Inspect first error, exit code, fatal signal, OOM logs |
| Container restarted | Inspect kubelet/Engine reason and last terminated state |
| Pod `CrashLoopBackOff` | Collect previous logs, events, image digest, configs |
| Pod `Running` yet `NotReady` | Check readiness policy, dependency health, ingress endpoints |
| Liveness failed | Check probe timeout/path, JVM CPU/throttling, deadlock/GC |
| Tomcat port open yet WAR fails | Check webapp Context/deploy/JNDI/classloader logs |
| Rollout stalled | Check new revision health, scheduling, resource quotas |

To tell GC/CPU-induced liveness failures from app deadlocks, capture JFR/thread dumps within an approved window—never trigger full GCs or heap dumps en masse while memory is tight.

### 33.3. Step 3 — Preserve Root Evidence

Collect at minimum:

~~~text
First failure timestamp, error fingerprint, release version
Exit code, signal, OOMKilled field (if available)
Restart attempt count / backoff state / StartLimit state
Previous-run logs and relevant Pod/systemd/Docker events
JVM heap/GC and container memory/CPU prior to termination
Proxy error rate and request latency
Any simultaneous dependency outage/deploy/secret change
~~~

Store in protected incident storage. During severe customer outages, never delay safe rollbacks just to gather every diagnostic file; **capture essential metadata first if feasible**, saving heavy heap dumps for isolated staging reproductions.

### 33.4. Step 4 — Mitigate Harm Immediately

Depending on the evidenced hypothesis and surviving healthy replicas:

- **Single failing node:** drain/remove from routing, keep healthy nodes up, investigate the isolated node.
- **Bad new release:** freeze rollout and roll back respecting schema/state compatibility.
- **DB/downstream outage:** never restart every JVM; shed load/retries and rely on readiness/degraded modes.
- **Climbing OOM:** throttle heavy endpoints, cap concurrency, scale carefully, and preserve memory metrics.
- **Bad TLS/Secret config:** fix source/permissions directly without raising restart frequency.
- **Bad probe timeouts:** tune from measured startup/GC/throttling data without disabling checks indefinitely.

If a systemd unit exhausted its restart budget and entered failed state, **that safety cap worked**. Start it cleanly only after fixing the root cause.

### 33.5. Step 5 — Canary Recovery

1. Deploy the fix or rollback onto one controlled-routing instance.
2. Confirm startup completes, the process stabilizes, and liveness/readiness pass.
3. Smoke-test primary HTTP routes, TLS, sessions, and database access.
4. Watch 5xx, p99, CPU/GC, memory, and restart counts across an observation window.
5. Expand rollout gradually while ensuring no dependency overload.
6. If the same fingerprint recurs, halt rollout and escalate.

Never declare resolved merely because `kubectl get pods` momentarily printed `Running`. Confirm **service recovery** under real traffic or representative checks.

### 33.6. Step 6 — Write the Postmortem

Example:

~~~text
Incident: orders startup loop
Trigger: new image references absent keystore mount
First failure: FileNotFoundException at 13:00:02Z
Amplifier: Pod restart backoff; readiness never became true
Customer impact: route unavailable / 503
Mitigation: stop rollout and restore prior compatible release
Permanent fix: config validation and secret-mount preflight in CI/staging
Detection improvements: deployment progress alert, previous logs retention
Regression test: start canary with invalid secret path and assert rollout fails
~~~

Separate **trigger**, **root cause**, **amplifiers**, **impact**, **mitigation**, and **preventive actions**. Never write "Kubernetes broke by restarting forever" when logs show bad startup config; the restart policy worked as intended while CI/release gates lacked validation.

## 34. Dangerous Misconceptions

**"Restart=always means high availability."** No. If 100% of startups fail, the service stays down; HA needs readiness, replicas, rollbacks, and root fixes.

**"A Running container means Tomcat is ready."** No. The JVM may still be booting, a Context may have failed, or routes may return 500.

**"Liveness=false when the DB drops so we should restart the JVM."** Usually wrong if the JVM recovers cleanly once the DB returns; readiness and liveness serve different roles.

**"Readiness=false makes Kubernetes restart the container."** Wrong. Readiness controls traffic routing, not container restarts.

**"CrashLoopBackOff means Kubernetes gave up permanently."** No. Kubelet is waiting through backoff before retrying.

**"CrashLoopBackOff is a Pod phase."** Wrong. It is a container waiting-state reason shown under `STATUS`.

**"Kubernetes Deployments automatically roll back when the deadline expires."** Not by default; Deployments flag non-progressing conditions requiring CI/CD or operator action.

**"A new Pod with restartCount=0 proves zero prior crashes."** Wrong. Pod recreation resets identities and counters; keep off-Pod history.

**"Docker HEALTHCHECK unhealthy triggers --restart=on-failure."** Not in standard Docker Engine; restart policies react to process termination.

**"Compose depends_on service_healthy guarantees the DB stays healthy."** No. It only coordinates startup order per version/behavior, not runtime SLAs.

**"systemctl reset-failed fixes app errors."** No. It resets systemd failure states/counters without touching code or configs.

**"StartLimitIntervalSec=0 makes services more resilient."** It disables rate limiting and invites startup storms.

**"SIGTERM guarantees every HTTP request completes."** No. It requires graceful shutdown, traffic draining, and sufficient grace budgets.

**"preStop sleep 30 seconds gives the JVM 30 extra seconds."** No. `preStop` consumes the shared `terminationGracePeriodSeconds` budget.

**"SIGKILL is just a faster SIGTERM."** No. SIGKILL prevents Java shutdown hooks from running.

**"Exit 137 definitely means Java heap OOME."** Wrong. It normally reflects `SIGKILL`, either container `OOMKilled` or another kill; verify evidence.

**"Just raise -Xmx to stop OOMKilled."** No. Container memory also holds Metaspace, direct buffers, thread stacks, and native allocations.

**"Whenever a JVM dies, a heap dump is generated."** Not guaranteed on OS OOMKill/SIGKILL, full disks, or non-Java fatal crashes.

**"Restart Tomcat whenever one WAR fails."** Not always. Multi-WAR Tomcat may serve sibling Contexts fine; restarting the whole JVM widens blast radius.

**"Running catalina.sh start under systemd Type=simple is fine."** Avoid it when the script daemonizes and systemd tracks the wrong PID; prefer foreground execution with tested signal handling.

**"A container running java -jar in the background still gets SIGTERM cleanly."** Unreliable; use exec-form `ENTRYPOINT` or an `exec` wrapper.

**"Restarting rolls back DB transactions and HTTP side effects exactly once."** No. Enforce transactions, idempotency, and reconciliation.

**"Silence alert fatigue by ignoring all restarts."** Wrong. Fingerprint errors and monitor recurrence/escalation instead of hiding failures.

**"Scaling replicas fixes a broken image."** Wrong. It multiplies crash loops when every replica runs the same broken artifact/config.

**"A single health endpoint checking every dependency is best."** No. Dependency-heavy liveness spreads outages; readiness and business checks follow distinct contracts.

**"Restart policies in Docker, systemd, and Kubernetes are equivalent."** No. Thresholds, backoff, state, health, and rollout semantics all differ.

## 35. Design and Implementation Checklist

### 35.1. Lifecycle Ownership

- [ ] One clear layer owns application process/container restarts.
- [ ] Know when processes/Pods/containers restart (on exit, liveness fail, or scheduler action).
- [ ] No conflicting external scripts/watchdogs killing or restarting processes blindly.
- [ ] No detached `catalina.sh start` inside supervisors expecting foreground JVMs.
- [ ] Docker/container entrypoints run the JVM foreground with proper signal forwarding.
- [ ] Tested PID 1, SIGTERM/SIGKILL, and grace timeouts in staging.
- [ ] Planned stops/rolling deploys separated from unexpected crashes.

### 35.2. Restart Budgets and Probes

- [ ] Retry/backoff/rate limits fit runtime mechanics and service SLOs.
- [ ] systemd `StartLimit*` configured and never disabled arbitrarily.
- [ ] Docker `on-failure:N`/`always` justified; Docker `HEALTHCHECK` not mistaken for auto-restart.
- [ ] Deployments use Pod `restartPolicy=Always` per controller rules, not Job `backoffLimit`.
- [ ] Kubernetes `startupProbe` covers cold starts, WAR scanning, and startup tasks.
- [ ] Liveness verifies JVM self-progression without restarting the cluster over transient DB glitches.
- [ ] Readiness reflects traffic-serving eligibility without heavy queries.
- [ ] Probe paths, ports, Context paths, and management ports tested directly.
- [ ] Guardrails exist if all replicas turn unready simultaneously.
- [ ] Alerts detect repeated restarts even when Pods briefly turn Ready.

### 35.3. Tomcat and JVM

- [ ] Know whether each JVM runs one or multiple WARs/Contexts and corresponding restart blast radius.
- [ ] Alerts detect failed Contexts even while the Tomcat process stays up.
- [ ] Measured CPU/GC, JVM heap/RSS/native memory, and container limits.
- [ ] Processes distinguish Java OOME from container `OOMKilled` via logs/events.
- [ ] Never size `-Xmx` flush against the memory limit without native headroom.
- [ ] Owned executors, DataSources, background jobs, and `ThreadLocal`s clean up on lifecycle stop.
- [ ] Active HTTP requests and client retries follow clear timeout/idempotency rules.
- [ ] Local/persistent/shared session strategies and failover limits documented.
- [ ] Zero secrets or session IDs stored in metric labels or logs.

### 35.4. Logs, Alerts, and Releases

- [ ] Logs and JVM/OS events shipped outside container/Pod lifecycles.
- [ ] Able to locate the **first error** and `--previous` logs (while retained), not just latest logs.
- [ ] Pod UID/container ID, release version, and image digest captured in incident context.
- [ ] GC logs/JFR/heap dumps enforce storage budgets, security, encryption, and retention.
- [ ] Alerts separate planned rollouts from crashes/OOM/probe kills while keeping user-impact alerts active.
- [ ] Repeated faults fingerprinted with first seen/last seen/count and escalation rules.
- [ ] Thresholds track Ready replicas, p95/p99/5xx, uptime/restarts, and rollout progress.
- [ ] Canary/rollback rehearsed for images/configs that fail startup.
- [ ] Clear authorization on who may run `reset-failed`, delete Pods, `rollout undo`, or scale.
- [ ] No infinite auto-restarts hiding root-cause investigation.

## 36. Summary: Recovery Does Not Mean the Fault Is Gone

**Controlled restarts** act as an operational safety net: when a Java/Tomcat process dies unexpectedly, the supervisor retries after a cooldown, backed by **restart budgets/backoff, readiness gating, preserved first-failure evidence, recurrence alerts, and rollback paths**. For faults unfixable by restarts—bad configs, missing secrets, incompatible images, DB outages, or memory leaks—unbounded retries only repeat failure.

With **systemd**, supervise a foreground JVM using `Restart=on-failure` and `StartLimit*`; with **Docker**, separate exit-driven restart policies from `HEALTHCHECK` labels; with **Kubernetes**, separate kubelet container restarts/`CrashLoopBackOff`, startup/liveness/readiness probes, Deployment rollouts, and Pod replacement. None of these mechanisms are **1:1 interchangeable**.

For Tomcat specifically, pay close attention to **graceful HTTP draining, `ServletContext`/resource cleanup, session state, and multi-WAR blast radius**. A failed Context in standalone Tomcat may leave the JVM running, while `OOMKilled` can strike before the JVM ever writes a heap dump. Declare an incident resolved only when **user SLOs, readiness, error rates, and resource headroom stabilize**—not merely when the process looks "Running".

## References

- [systemd.service manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): `Restart`, `RestartSec`, service failure/watchdog/stop behavior.
- [systemd.unit manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): `StartLimitIntervalSec`, `StartLimitBurst`, and unit lifecycle.
- [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): process execution, environment, and security context.
- [Docker — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): `no`, `on-failure`, `always`, and `unless-stopped`.
- [Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck): health commands, status, and timing options.
- [Docker Compose — Services reference](https://docs.docker.com/reference/compose-file/services/): restart policies, healthchecks, lifecycle, and stop grace.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): container restarts, Pod phases, `CrashLoopBackOff`, and termination.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probe behavior and configuration.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): `RollingUpdate`, rollout progress, and revision history.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions and `PodDisruptionBudget`.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): node/container log retention and logging architecture.
- [Apache Tomcat — RUNNING.txt and Config Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): startup/shutdown, Connectors, Contexts, and lifecycle config.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): shutdown of embedded servlet containers.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): Kubernetes probes, health/readiness, and exposure.
- [Oracle Java — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM diagnostics and Java Flight Recorder.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors, saturation, and incident detection.

**Environment note:** systemd, Docker Engine/Compose, Kubernetes, Spring Boot, Tomcat, and JDK examples use common instructional syntax; exact keys, defaults, cgroup behavior, backoff timings, and probe/termination semantics vary by **version**. Verify documentation, permissions, network policies, resource quotas, and live behavior **on your actual runtime** before applying.
