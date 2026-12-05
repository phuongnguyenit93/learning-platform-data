# Readiness, Liveness, and Telemetry Backends

> **Chapter:** Actuator and Operations  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Direction:** Use Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application. Learn module graphs, Actuator, event metrics, tracing, and context propagation to verify modular architecture in production operations.

## 1. Why Does an Application Need Multiple Availability Signals?

A Spring Boot application has `order`, `inventory`, `payment`, and `notification` application modules. The application may have started up successfully yet still not be ready to accept requests. For example:

- The Spring context is created, but the application is still loading configuration data.
- An essential local cache has not warmed up yet.
- An initialization task has not finished.
- The application is shutting down and must reject new requests.
- A local component is deadlocked or unrecoverable.
- The OpenTelemetry Collector or trace backend is temporarily not accepting telemetry.

If you only check whether the process is alive or the HTTP port is open, the orchestrator cannot distinguish these situations. Spring Boot Actuator provides health endpoints and availability states; Kubernetes consumes them via startup, liveness, and readiness probes.

Key distinction: **an application's ability to serve requests and its ability to send telemetry to a backend are two separate operational concerns**. A Collector outage does not automatically mean the ordering application cannot serve customers.

### Learning Objectives

After this lesson, learners can:

1. Distinguish startup, liveness, and readiness probes by the action Kubernetes takes.
2. Explain `LivenessState`, `ReadinessState`, and `ApplicationAvailability` in Spring Boot.
3. Configure Actuator health groups for Kubernetes.
4. Choose the right health indicators for readiness and avoid putting external dependencies into liveness.
5. Expose readiness/liveness paths on the main application port when the management server uses a separate port.
6. Monitor the OpenTelemetry Collector and telemetry pipeline independently.
7. Cross-check Actuator, module metadata, event metrics, and traces when troubleshooting incidents.

## 2. Three Types of Kubernetes Probes

Kubernetes provides three probes, each serving a distinct purpose:

| Probe | Question | On Consecutive Failures | When to Use |
|---|---|---|---|
| Startup | Has the application finished its startup phase? | Kubelet stops and restarts the container per restart policy | Slow startup needing sufficient initialization time |
| Liveness | Can the application still continue operating? | Kubelet restarts the container | Deadlock or unrecoverable internal failure |
| Readiness | Can the Pod currently accept traffic? | Pod is marked not ready and removed from Service traffic endpoints | Initializing, draining, overloaded, or missing a mandatory dependency |

### 2.1. Startup Probe

The startup probe runs only during startup. Until it succeeds, kubelet holds off running liveness and readiness probes for that container.

This is useful when the application needs time to:
- Initialize the Spring context and beans.
- Run required bootstrap tasks.
- Load reference data.
- Warm up caches.
- Complete controlled migrations or preparation steps.

If the startup probe exceeds its failure threshold, kubelet stops the container and applies the restart policy. Once the startup probe succeeds, liveness and readiness begin running.

### 2.2. Liveness Probe

Liveness answers: **is this process still capable of continuing its work on its own?**

A fitting example is an application deadlocked in a core component, unable to process work and lacking any self-recovery mechanism. If liveness fails enough times, Kubernetes restarts the container.

Liveness should not fail simply because a database, message broker, external API, or telemetry backend temporarily loses connectivity. If all Pods check an external dependency and all get marked as liveness failures, Kubernetes may restart them all at once, amplifying load on the failing dependency and causing a cascading failure.

### 2.3. Readiness Probe

Readiness answers: **can this Pod accept new requests right now?**

If readiness fails, the container keeps running. Kubernetes marks the Pod not ready and stops sending normal Service traffic to that Pod until readiness succeeds again.

Readiness is useful when:
- The application has not finished starting up.
- A dependency mandatory for processing requests is unavailable.
- The application is draining traffic for maintenance.
- The system intentionally sheds load from an instance.
- An internal business state temporarily prevents the instance from accepting requests.

The readiness probe runs throughout the container's lifecycle, so check logic must be lightweight, bounded by timeouts, and avoid heavy load.

### 2.4. Comparison Through a Scenario

Suppose the ordering system's database pauses for two minutes while the application and local cache stay healthy:
- Liveness still passes: the process is not deadlocked and remains able to recover.
- Readiness can fail if the database is genuinely mandatory to serve current requests.
- The startup probe is irrelevant after startup completes.
- When the database recovers, readiness can pass again and the Pod resumes receiving traffic.

Do not automatically choose to remove Pods from traffic whenever a database fails. If all replicas depend on that same database, marking all of them not ready does not fix the outage and may remove every endpoint from the service. Decide based on actual serving capability, degrade/fallback mechanisms, and the application's fault-tolerance strategy.

## 3. Spring Boot Application Availability

Spring Boot models availability using two primary states:
- `LivenessState`: `CORRECT` or `BROKEN`.
- `ReadinessState`: `ACCEPTING_TRAFFIC` or `REFUSING_TRAFFIC`.

States are managed via `ApplicationAvailability`. An application can read the current state or publish an `AvailabilityChangeEvent` to signal state changes.

### 3.1. Availability Lifecycle at Startup

A typical Spring Boot lifecycle:

| Phase | Liveness | Readiness | HTTP Server |
|---|---|---|---|
| Starting | `BROKEN` | `REFUSING_TRAFFIC` | Not started yet |
| Application context refreshed | `CORRECT` | `REFUSING_TRAFFIC` | May not accept traffic yet |
| Application runners finished, app ready | `CORRECT` | `ACCEPTING_TRAFFIC` | Accepting requests |
| Graceful shutdown started | `CORRECT` | `REFUSING_TRAFFIC` | Rejecting new requests while draining |

Spring Boot emits availability events during startup and shutdown phases. Actuator reads these states through the corresponding health indicators.

### 3.2. Default Health Indicators

When Actuator supports Kubernetes probes, Spring Boot provides:

| Health Indicator | Reflected State |
|---|---|
| `livenessstate` | `LivenessStateHealthIndicator` |
| `readinessstate` | `ReadinessStateHealthIndicator` |

These two indicators are placed in dedicated health groups:
- `/actuator/health/liveness`
- `/actuator/health/readiness`

In Kubernetes environments, Spring Boot automatically configures the probe health groups. You can enable them explicitly via `management.endpoint.health.probes.enabled` when testing outside Kubernetes or configuring proactively.

**The aggregate health endpoint `/actuator/health` is not equivalent to readiness or liveness.** Global health may include many other indicators; Kubernetes should invoke the specific group dedicated to each probe's action.

## 4. Configuring Actuator Health Groups

A basic configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
~~~

Meaning:
- Expose only the `health` endpoint over the web in this example.
- Enable liveness/readiness health groups.
- Create additional paths on the application's main HTTP port.
- Hide health details from normal probe clients.

When `add-additional-paths` is enabled, Spring Boot provides:

| Path on Main Application Port | Health Group |
|---|---|
| `/livez` | Liveness |
| `/readyz` | Readiness |

Without additional paths, probes can use the paths under Actuator:
- `/actuator/health/liveness`
- `/actuator/health/readiness`

### 4.1. Why Check on the Main Application Port?

Some systems place Actuator on a separate management port using `management.server.port`. If probes call only the management port, they can pass even while the main web server fails, cannot accept connections, or cannot serve requests.

With `management.endpoint.health.probes.add-additional-paths=true`, Spring Boot exposes liveness/readiness paths on the **main server port**, routing probes through the same web server used by real traffic.

If custom paths are needed, health groups support configuring `additional-path` with a `server:` or `management:` prefix. The prefix determines which port exposes the path; the additional path is a single path segment.

## 5. Adding Probes to a Kubernetes Deployment

Example Deployment for a Spring Boot application listening on port 8080:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: shop-service
  template:
    metadata:
      labels:
        app: shop-service
    spec:
      containers:
        - name: shop-service
          image: example.invalid/shop-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

This is a learning example; replace the image, namespace, security context, and parameters to fit your deployment environment.

### 5.1. Reading Probe Parameters

| Field | Meaning |
|---|---|
| `periodSeconds` | Interval between checks |
| `timeoutSeconds` | Maximum time to wait for a single check |
| `failureThreshold` | Consecutive failures before the probe is considered failed |
| `successThreshold` | Consecutive successes to recover after failure; liveness/startup require `1` |
| `initialDelaySeconds` | Wait time before the first check if not governed by a startup probe |

In the example, the startup probe gives the application up to roughly 300 seconds (30 × 10 seconds) to finish startup. Once startup succeeds, liveness and readiness begin running.

If readiness fails three times, the Pod is marked not ready; the container keeps running and probing continues. If liveness fails three consecutive times, kubelet restarts the container per restart policy.

Do not choose a timeout too close to the health endpoint's normal response time. A probe timing out from CPU contention or heavy load can trigger unnecessary restarts.

## 6. Choosing a `HealthIndicator` for Readiness

Spring Boot **does not automatically add all external health indicators to the readiness group**. By default, the readiness group reflects the application's readiness state. Developers decide whether to include additional indicators.

For example, if every order request requires the database and has no fallback:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,db
~~~

`db` is the database health contributor provided by Spring Boot auto-configuration when configured appropriately. When the database health indicator is not `UP`, the readiness group can report not ready.

### 6.1. When Should a Dependency Be Added to Readiness?

Include a dependency in readiness only if all of these conditions hold:
1. Incoming requests to the Pod cannot be handled properly when that dependency is unavailable.
2. The application has no valid fallback or degraded mode for those requests.
3. Checking the dependency has an explicit timeout and avoids excessive load.
4. When the dependency recovers, readiness can recover without restarting the Pod.
5. Removing some Pods from traffic will not overload the rest or take down the entire service.

If the application can serve read-only requests from cache during a brief database pause, an overly broad database readiness check could pull out instances still capable of serving partial traffic. In complex systems, consider role-based health groups or dedicated readiness policies.

### 6.2. Why Not Put External Dependencies in Liveness?

Never configure the liveness group like this:

~~~yaml
management:
  endpoint:
    health:
      group:
        liveness:
          include: livenessState,db,redis
~~~

If the database or Redis briefly loses connectivity, every container could be restarted even though the process is healthy. Restarting does not fix the database or Redis; it only opens fresh connections and increases pressure on the failing dependency.

Liveness should reflect **internal, unrecoverable** process failures. External dependencies belong in readiness or a dedicated diagnostic health group.

## 7. Actively Changing `ApplicationAvailability`

Spring Boot lets the application change availability states via `AvailabilityChangeEvent`. The following example shows a component switching the application to refuse traffic during local maintenance:

~~~java
package com.acme.shop.availability;

import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
class MaintenanceAvailability {
    private final ApplicationEventPublisher events;

    MaintenanceAvailability(ApplicationEventPublisher events) {
        this.events = events;
    }

    void stopAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.REFUSING_TRAFFIC);
    }

    void resumeAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.ACCEPTING_TRAFFIC);
    }
}
~~~

When readiness changes to `REFUSING_TRAFFIC`, the readiness health indicator reflects the new state. When switched back to `ACCEPTING_TRAFFIC`, the Pod can resume receiving traffic if all other conditions are met.

### 7.1. When Should `LivenessState.BROKEN` Be Set?

Mark `LivenessState.BROKEN` only when the application detects a severe local error that cannot recover through normal mechanisms—for instance, a core internal component has failed to the point where restarting is the sensible recovery action.

Do not use liveness state to report:
- A database undergoing maintenance.
- An unreachable OpenTelemetry Collector.
- A trace backend rejecting exports.
- A temporary external API error.
- An event listener retrying.

None of those situations prove the process must be restarted.

## 8. The Telemetry Backend Is a Separate Operational Path

With Spring Modulith, teams can use Micrometer Observation/Tracing to produce module invocation spans, event metrics, and HTTP observations. Spans can flow through an OpenTelemetry exporter to a Collector, then onward to Tempo, Jaeger, or a compatible backend.

~~~mermaid
flowchart LR
    App["Spring Boot + Spring Modulith"]
    Obs["Micrometer Observation / Tracing"]
    Exporter["OTLP exporter"]
    Collector["OpenTelemetry Collector"]
    Backend["Trace backend"]
    Client["Client / Service"]
    App --> Obs --> Exporter --> Collector --> Backend
    App -.->|"Business traffic"| Client
~~~

If the Collector or trace backend loses connectivity:
- The application can continue processing orders.
- The exporter can retry or buffer batches in a queue depending on configuration.
- The queue can grow, fill up, and drop telemetry.
- Dashboards may miss traces or update with delay.
- Application liveness/readiness should not automatically flip to `DOWN` solely because the telemetry backend failed.

**Telemetry is observational evidence, not automatically a business dependency of requests.** If the organization mandates auditing or durable transaction logging, design a durable business event log/audit store. Never treat a trace exporter or Collector as guaranteed transaction storage.

## 9. Monitoring the Health of the OpenTelemetry Collector

The Collector has its own extensions and internal telemetry. These help monitor the Collector independently of the application's health endpoint.

### 9.1. Health Check Extension

Example extension configuration:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

Declaring the extension under `extensions` is not enough; it must be activated under `service.extensions`. The health check endpoint reports the Collector's health status according to the deployed extension/version.

The health check endpoint **does not prove that traces were durably stored or are queryable in the backend**. It is just one signal about Collector status. You still must monitor receivers, exporters, queues, and the backend.

### 9.2. Internal Telemetry Metrics

The Collector emits metrics to observe its process and telemetry ingestion/export components. Depending on version and configuration, common metrics include:

| Metric | Operational Question |
|---|---|
| `otelcol_receiver_accepted_spans` | How many spans did the Collector accept? |
| `otelcol_receiver_refused_spans` | How many spans did the receiver refuse? |
| `otelcol_exporter_sent_spans` | How many spans did the exporter send successfully? |
| `otelcol_exporter_send_failed_spans` | How many spans failed to send to the destination? |
| `otelcol_exporter_enqueue_failed_spans` | How many spans failed to enqueue? |
| `otelcol_exporter_queue_size` | How many batches are currently in the queue? |
| `otelcol_exporter_queue_capacity` | How many batches can the queue hold? |
| `otelcol_process_memory_rss` | How much resident memory is the Collector using? |
| `otelcol_process_uptime` | How long has the Collector been running? |

The Collector typically exposes internal Prometheus metrics at `127.0.0.1:8888/metrics` in default distribution configurations. Endpoints and metric names vary by Collector version, distribution, and telemetry config; verify against your running configuration.

### 9.3. Interpreting Received and Sent Telemetry

Some signal patterns:

| Observation | Likely Area to Investigate |
|---|---|
| Accepted increases, sent increases proportionally | Ingest/export flow is working |
| Accepted increases, queue size climbs steadily | Exporter or backend is slower than ingestion rate |
| Queue near capacity, enqueue failures rising | Queue full; risk of dropping telemetry |
| Sustained rise in send failures | Network, auth, TLS, or backend issue |
| Refused spans increasing | Receiver rejecting data or overloaded |
| Accepted stays flat | App not sending, no spans emitted, sampling drops traces, or receiver not accepting |
| Sent increases yet backend finds no traces | Check routing, tenant, retention, indexing, and backend query |

Do not rely on a simple accepted/sent ratio as definitive proof of data loss. Sampling, filtering, routing, retries, queues, and latency can cause numbers to diverge over short windows. Compare matching signal types across sufficiently long windows while checking logs and queue states.

## 10. Should the Telemetry Backend Be Included in Application Readiness?

Usually **no**.

Suppose the `order` service sends spans to the Collector. If the Collector pauses briefly:
1. Order requests can still be processed and committed successfully.
2. The trace exporter can retry or drop spans once its queue fills.
3. Tracing dashboards temporarily show gaps.
4. If readiness checks the Collector, every `order` Pod could be pulled from the Service.
5. Traffic could shift to other services/replicas even though ordering logic still works.

As a result, a telemetry observability issue turns into a user-facing service outage.

### 10.1. How to Separate Health Signals

| Health Signal | Where Checked | Action on Failure |
|---|---|---|
| App liveness | Actuator `/livez` | Restart when the process cannot self-recover |
| App readiness | Actuator `/readyz` | Stop sending new traffic to the Pod |
| Collector health | Collector `health_check` extension | Alert or reschedule/orchestrate the Collector |
| Collector pipeline | Internal metrics, logs, queues, and exporter failures | Investigate backlog, retries, network, and backend |
| Trace backend ingest/query | Synthetic traces or backend health/ingest metrics | Alert the observability team |
| Business audit/event durability | Event store/outbox/audit subsystem | Apply business policy and recover data |

If you want a diagnostic view in Actuator, create a separate health group named `telemetry` for a custom contributor. For example, `/actuator/health/telemetry` lets operators inspect telemetry connectivity status. **Do not add this group to liveness or readiness by default.**

### 10.2. When Is Telemetry Truly a Mandatory Dependency?

Only when a business contract specifies that requests must not be accepted unless a durable audit record is written should auditing govern request acceptance. Even then, distinguish:
- Is the audit record persisted durably with appropriate transaction semantics?
- Does the telemetry backend guarantee durability and commit acknowledgment?
- Are retry, outbox, and deduplication mechanisms in place?
- Could losing telemetry render business data unauditable?

Trace exporters are typically designed for observability and may sample or drop data; never use them as the sole audit log.

## 11. Securing Health Endpoints and Avoiding Information Leaks

Health endpoints can disclose database, broker, filesystem, remote service, or exception details. Therefore:
- Expose only endpoints needed for probes.
- Never expose all Actuator endpoints to public networks.
- Restrict management interface access via network policies, authentication, or proper ingress rules.
- Use `show-details: never` for public probe endpoints.
- When details are needed, provide an authenticated internal management endpoint accessible only to operators.
- Health checks must have timeouts and avoid expensive repeated queries on every kubelet call.
- Avoid putting connection strings, credentials, tenant IDs, or sensitive data into health details.

The minimal example above exposes only `health`. If adding `metrics`, `prometheus`, or `modulith`, evaluate permissions and network exposure separately.

## 12. Verifying with Spring Modulith and Actuator

In a Spring Modulith application, different sources of evidence answer different questions:

| Source | Question |
|---|---|
| `/actuator/health/liveness` | Is the process in liveness state `CORRECT`? |
| `/actuator/health/readiness` | Is the application `ACCEPTING_TRAFFIC`? |
| `/livez` and `/readyz` | Is the main HTTP connector serving probe paths? |
| `/actuator/modulith` | Which application modules are recognized at runtime? |
| `/actuator/metrics` | Which meters are registered? |
| `module.events.published` | Are event publications instrumented? |
| Trace backend | Which module invocations did a real request traverse? |
| Collector internal metrics | Is telemetry being received and exported? |

A realistic scenario:
- `/readyz` returns success.
- `/actuator/modulith` lists `order`, `inventory`, and `payment` modules.
- `module.events.published` increases.
- Collector `otelcol_exporter_send_failed_spans` increases and the queue grows.
- The tracing backend shows no new traces.

Logical conclusion: **the application can still serve traffic, but the telemetry pipeline is failing**. Inspect the Collector exporter, network, auth/TLS, queue, and backend ingest. Do not restart the entire ordering application just because the trace backend temporarily stopped accepting spans.

## 13. Ordered Troubleshooting Workflow

### Step 1 — Identify Which Probe Is Failing
- Startup probe: is the application failing to start within the configured deadline?
- Liveness probe: is the process deadlocked or internally broken?
- Readiness probe: is the application refusing traffic or is a mandatory dependency failing?
- Collector health: is the Collector itself returning a healthy status?

Do not draw conclusions from overall Pod state alone; inspect probe events and specific endpoint responses.

### Step 2 — Check Ports and Paths

Confirm kubelet calls the right port:
- Main server port with `/livez` and `/readyz` when additional paths are enabled.
- Management port with `/actuator/health/liveness` and `/actuator/health/readiness` if configured that way.

When using a separate management port, test the main connector independently.

### Step 3 — Inspect Health Contributors

If readiness is `DOWN`, identify which contributor caused the group to go `DOWN`. Check include/exclude config to see whether any external health indicator was added.

### Step 4 — Separate Application Failures from Telemetry Failures

If the application is ready yet traces are missing:
- Check exporter logs and retries.
- Check Collector accepted/refused spans.
- Check exporter queues and send failures.
- Check backend ingest, tenant, and query settings.
- Check sampling and observation predicates if configured.

### Step 5 — Verify Business Behavior

Cross-check request responses, committed data, event publication state, and business logs. A published metric or missing trace alone does not prove whether a request succeeded or failed.

### Step 6 — Recover and Observe

After fixing, verify readiness stabilizes, queues drain back to normal, send failures stop increasing, and new traces become queryable in the backend.

## 14. Practice: Simulating Readiness and a Telemetry Backend Outage

Set up a Spring Boot application with `order`, `inventory`, and `notification` modules, Actuator health probes, and an OpenTelemetry Collector.

### Part A — Application Probes
1. Enable Actuator health probes.
2. Enable additional paths on the main server port.
3. Configure Kubernetes startup, liveness, and readiness probes.
4. Send requests while the application is still initializing; confirm the Pod does not yet receive traffic.
5. After startup finishes, confirm readiness transitions to `ACCEPTING_TRAFFIC`.
6. Transition the application to `REFUSING_TRAFFIC` via an availability event; confirm the Pod is removed from Service endpoints while the process is not restarted.
7. Restore `ACCEPTING_TRAFFIC` and confirm the Pod receives traffic again.

### Part B — Dependencies and Liveness
1. If the database is a mandatory dependency, add `db` to the readiness group.
2. Pause the database in the test environment.
3. Observe readiness failing while liveness continues to pass.
4. Restore the database and confirm readiness recovers.
5. Simulate an unrecoverable internal error in the test environment; evaluate whether `LivenessState.BROKEN` should be published.

### Part C — Telemetry Backend Outage
1. Enable the Collector `health_check` extension and internal metrics.
2. Send a request traversing at least two modules to generate spans.
3. Confirm the Collector accepts spans and the exporter sends them to the backend.
4. Temporarily sever the Collector-to-backend connection in the test environment.
5. Monitor queue size, send failures, enqueue failures, and Collector logs.
6. Confirm the application's `/readyz` still reflects business serving capability rather than flipping `DOWN` solely because the trace backend lost connectivity.
7. Restore the backend, verify retries/queues drain, and query new traces.

### Expected Results Table

| Scenario | App Liveness | App Readiness | Primary Action |
|---|---|---|---|
| Starting up, not finished | Not checked yet if startup probe hasn't passed | Not checked yet if startup probe hasn't passed | Wait for startup probe |
| App ready | UP | UP | Serve traffic |
| App actively draining | UP | DOWN/REFUSING_TRAFFIC | Stop new traffic |
| Mandatory database down and included in readiness | UP | DOWN | Remove from traffic, wait for recovery |
| Collector/telemetry backend down | UP | Usually remains UP | Investigate telemetry pipeline |
| Unrecoverable app deadlock | DOWN/BROKEN | Possibly DOWN | Restart container |
| Trace backend recovered | UP | UP | Confirm exports and trace visibility |

These are expected outcomes for the practice scenario, not output from a Kubernetes cluster executed in this repository.

## 15. Common Design Mistakes

### 15.1. Using Global Health as Liveness

`/actuator/health` may contain DB, broker, disk space, or other indicators. Using global health for liveness can let external dependencies trigger container restarts. Always use a dedicated liveness health group.

### 15.2. Adding Every Dependency to Readiness

If every service checks the same database or broker, a brief outage can pull every Pod from the Service. Add only dependencies strictly required to serve requests and account for fallbacks or circuit breakers.

### 15.3. Putting Actuator on a Management Port and Probing Only That Port

The management health endpoint can return success even when the main server connector is down. Use additional paths on the main port or design probes to exercise the HTTP path real traffic uses.

### 15.4. Using Liveness Instead of Retries

A flaky external API is no reason to restart a process. Use timeouts, bounded retries, circuit breakers, and fallbacks at the dependency call layer. Liveness is strictly for unrecoverable internal state.

### 15.5. Adding the Collector to App Readiness

The Collector may be redeployed, restarted, or lose backend connectivity while the application still serves requests. If readiness depends on the Collector, a telemetry outage can cost a business service its traffic. Monitor the Collector and backend with their own health endpoints, internal metrics, and synthetic telemetry.

### 15.6. Assuming Collector Health `UP` Means Traces Were Saved

The health check extension only confirms Collector health status per the extension. It does not prove the exporter sent successfully, the backend received data, data was persisted durably, or queries return traces. Monitor accepted/sent/failed/queue metrics and verify the backend.

### 15.7. Expensive or Side-Effecting Health Checks

Never run migrations, publish events, send test traces, or run heavy queries on every kubelet readiness call. Health checks should be lightweight, bounded by timeouts, and never mutate business data.

## 16. Self-Check Questions

**Question 1.** When a readiness probe fails, does Kubernetes restart the container?

**Answer:** No. The Pod is marked not ready and stops receiving normal Service traffic; the container keeps running and readiness continues to be checked.

**Question 2.** What can happen if a liveness probe fails repeatedly?

**Answer:** Kubelet stops and restarts the container according to the restart policy once the failure threshold is exceeded.

**Question 3.** How does a startup probe affect liveness and readiness?

**Answer:** When a startup probe is configured, kubelet delays running liveness and readiness probes until the startup probe succeeds.

**Question 4.** Why should the database not be added to liveness?

**Answer:** A database outage could cause every Pod to restart simultaneously even though the processes are healthy, increasing load and triggering a cascading failure.

**Question 5.** Does Spring Boot's default readiness group automatically contain all health indicators?

**Answer:** No. By default, readiness reflects the readiness state; developers decide whether to include indicators like `db` or custom checks.

**Question 6.** When `management.server.port` is separated from the main port, how do you verify the web server actually serving traffic?

**Answer:** Enable `management.endpoint.health.probes.add-additional-paths=true` to expose `/livez` and `/readyz` on the main server port.

**Question 7.** Does a successful Collector health endpoint prove the backend saved traces?

**Answer:** No. You must check exporter send failures, queues, backend ingest, and trace queryability.

**Question 8.** When the trace backend temporarily stops accepting telemetry, must the ordering application flip readiness to `DOWN`?

**Answer:** Usually no. If business operations can still be served, monitor and resolve the telemetry pipeline separately. Mandatory auditing requires its own durable storage mechanism.

**Question 9.** Does an increasing `module.events.published` counter prove listeners completed?

**Answer:** No. Publication and listener completion are distinct stages; cross-check publication state, logs, and business outcomes.

## 17. Production Deployment Checklist

- [ ] Startup, liveness, and readiness are defined for their three distinct purposes.
- [ ] Liveness reflects only unrecoverable internal failures.
- [ ] Readiness includes only dependencies strictly required to serve requests.
- [ ] The telemetry backend is not included in readiness by default.
- [ ] Behavior during an outage of a dependency shared across all replicas is clearly decided.
- [ ] Actuator exposes only health endpoints needed for probes.
- [ ] Health details are hidden from unauthorized clients.
- [ ] When using a separate management port, probes still exercise the main server connector.
- [ ] Startup probe allows enough time for application initialization.
- [ ] Timeout/period/failure thresholds match actual latency and load.
- [ ] Readiness can recover automatically after an outage.
- [ ] Collector `health_check` extension is enabled in `service.extensions`.
- [ ] Collector internal metrics are scraped/monitored.
- [ ] Alerts exist for refused spans, send failures, queue saturation, and enqueue failures.
- [ ] Backend ingest and synthetic traces/queries are checked when needed.
- [ ] Audit/event durability is handled by business-appropriate mechanisms rather than relying solely on trace exporters.
- [ ] Runbooks clearly distinguish application availability from telemetry pipeline health.

## 18. Key Takeaways

- **Startup probes** protect slow-starting apps; **liveness** governs restarts; **readiness** governs traffic routing.
- Spring Boot Actuator maps `ApplicationAvailability` to the `liveness` and `readiness` health groups.
- **Never put databases, brokers, external APIs, or telemetry backends in liveness.** Add dependencies to readiness only after evaluating serving capability and fallbacks.
- When the management server uses a separate port, additional paths let probes test the main server connector.
- **Collector health `UP` does not mean traces reached the backend.** Monitor receivers, exporters, queues, failed sends, and verify queries at the destination.
- Module graphs, Actuator health, event metrics, and tracing provide different kinds of evidence; never infer business state from a single signal alone.

## References

1. [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — Liveness/readiness health groups, additional paths, external state, and dependency warnings.
2. [Spring Boot — Application Availability](https://docs.spring.io/spring-boot/reference/features/spring-application.html) — `ApplicationAvailability`, `AvailabilityChangeEvent`, and lifecycle states.
3. [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html) — Health groups and Kubernetes probes in Boot 3.5.
4. [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/) — Kubelet behavior, failure thresholds, and probe configuration.
5. [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — Configuration examples and startup timing.
6. [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/) — Health check extension and enabling extensions in the `service` section.
7. [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/) — Internal metrics, exporter queues, accepted/refused spans, and send failures.
8. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Module observability and event metrics.
