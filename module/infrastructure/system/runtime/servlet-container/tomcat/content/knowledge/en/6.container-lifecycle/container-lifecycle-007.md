# Readiness, Liveness, and Request Acceptance Readiness State

## 1. Why Separate Readiness and Liveness?

A Tomcat process may be running while the application inside it is not yet ready to receive traffic. For example, the JVM has started and the HTTP port is open, yet Context is still loading configuration, initializing servlets, creating connection pools, or loading required data. Another case is an application that has started successfully while a critical database loses connectivity, leaving business requests unable to process.

Therefore, operations systems need to distinguish three questions:

- **Startup:** has the application completed its initial initialization phase?
- **Readiness:** can the instance currently accept and handle the kinds of requests the system routes to it?
- **Liveness:** is the process and application still functioning well enough to continue running, or has it entered an unrecoverable state requiring a restart?

These three states drive different decisions. Startup probes give applications a long enough startup window. Readiness decides whether to include the instance in the traffic-receiving pool. Liveness helps detect hangs or internal errors that cannot self-recover by continuing to run.

Do not use a single check for all three purposes. If a database temporarily loses connectivity, the application may need to stop accepting new requests to avoid cascading failures, yet the JVM remains alive and can reconnect on its own. In that case, readiness may fail while liveness still succeeds.

## 2. Tomcat Lifecycle States vs. Application Health States

Tomcat manages the lifecycle of Catalina components such as `Server`, `Service`, `Connector`, `Engine`, `Host`, and `Context`. These components go through initialization, startup, operation, shutdown, and destruction phases. A `Context` in the `STARTED` state indicates the container has completed the Context startup procedure according to Tomcat's mechanism.

However, `Context STARTED` does not automatically prove every business capability is ready. An application may initialize some components lazily (*lazy initialization*) when the first request arrives, need to load caches after deployment, or need to verify a critical dependency before serving transactions. Similarly, a Connector being `STARTED` or a TCP port listening proves only that the network layer opened a listener; it does not prove a specific Context is serving normally.

A useful application state model:

| Application State | Meaning | Startup | Readiness | Liveness |
|---|---|---|---|---|
| `STARTING` | Loading configuration and initializing mandatory components. | Not yet passing | Not yet passing | Usually passes during startup window |
| `READY` | Initialization complete and able to serve traffic. | Passing | Passing | Passing |
| `NOT_READY` | Process is alive but temporarily cannot safely accept traffic. | Passing | Not passing | Passing |
| `STOPPING` | Draining requests and preparing to stop. | Passing | Not passing | Usually passes until process exits |
| `FAILED` | Severe internal error prevents the application from operating properly. | Not passing or revoked | Not passing | Not passing |

These are application-managed states for health checks, not official Tomcat Lifecycle state names. Do not mechanically map every Catalina Lifecycle state directly to liveness or readiness.

## 3. What Does Readiness Check?

Readiness answers the question: *If the load balancer sends a new request to this instance right now, can the instance process it correctly under the service contract?* The check should reflect actual ability to serve traffic, accounting for essential application components.

A Tomcat web application might only be marked `READY` when:

1. Context has started successfully and critical servlets/filters/listeners have initialized.
2. Mandatory configuration has been read and validated.
3. Required resources such as datasources, message brokers, or authentication services are ready per application policy.
4. Caches or baseline data required for requests have been loaded if the system cannot serve safely without them.
5. The instance is not in maintenance, draining, or above defined overload thresholds.

Not every dependency must be checked in readiness. If an external service only supports an optional feature and the application can still answer most requests in a valid degraded mode, it is not always necessary to pull the instance from all traffic when that service fails. Readiness should reflect contractual ability to serve, not whether every peripheral system is green.

If the database is mandatory for every request, the application can transition to `NOT_READY` when it cannot acquire a connection or perform the minimum required operation. If the application supports serving cached reads during database outages, policy may still allow readiness and return degraded results. The decision must match the service's actual behavior.

## 4. What Does Liveness Check?

Liveness answers the question: *Is the process still capable of continuing operation, or is it hung or broken to the point of needing a restart?* A good liveness check inspects internal signals proving the process is still making progress—such as the health endpoint responding within the allowed timeout and internal state recording no unrecoverable errors.

Do not call databases, external REST APIs, or message brokers on every liveness check. If a dependency temporarily drops connectivity, liveness can fail repeatedly and cause the orchestrator to restart instances en masse. Restarting does not fix a dependency outage; it also wipes caches, loses in-memory sessions, and increases startup load.

Liveness should also not blindly return `200` just because the JVM exists. A JVM can stay alive while request threads are deadlocked, event loops stall, or the application has recorded an unrecoverable internal error. Choose signals sufficient to detect genuine failure while avoiding restarts triggered by network latency or transient dependency blips.

If the liveness endpoint shares the same Connector and request thread pool with normal traffic, when all threads are saturated the health endpoint may also time out. This can sometimes be a useful overload signal, or it can trigger a restart loop. Configure appropriate timeouts, failure thresholds, and resource limits; use thread pool and queue metrics to diagnose root causes.

## 5. Designing Health Endpoints for Servlet Applications

A common pattern is providing three internal endpoints within the application's Context:

| Endpoint | Succeeds When | Used For |
|---|---|---|
| `/health/startup` | Initial initialization is complete. | Startup probe |
| `/health/ready` | Able to accept business requests. | Readiness probe or load balancer health check |
| `/health/live` | Application is alive with no internal errors requiring restart. | Liveness probe |

If the application is deployed at Context `/orders`, the full URLs are `/orders/health/startup`, `/orders/health/ready`, and `/orders/health/live`. Endpoints must map to the right Context and not depend on business servlets that might be failing.

Endpoints should return HTTP `200` when passing and `503 Service Unavailable` when not passing. Never return redirects to a login page or HTML error page. Some probe systems treat `3xx` codes as success; redirects can cause an unready instance to be marked healthy. Response bodies should be concise and exclude stack traces, connection details, internal hostnames, credentials, or sensitive data.

Servlet example using the Jakarta Servlet API:

```java
package com.example.ops;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(
    urlPatterns = {
        "/health/startup",
        "/health/ready",
        "/health/live"
    },
    loadOnStartup = 1
)
public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String path = request.getServletPath();
        boolean healthy;

        switch (path) {
            case "/health/startup" -> healthy = HealthState.isStartupComplete();
            case "/health/ready" -> healthy = HealthState.isReady();
            case "/health/live" -> healthy = HealthState.isLive();
            default -> {
                response.sendError(HttpServletResponse.SC_NOT_FOUND);
                return;
            }
        }

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.setStatus(healthy
                ? HttpServletResponse.SC_OK
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.getWriter().println(healthy ? "ok" : "not-ready");
    }
}
```

The example uses switch rules with `case ->` labels (Java 14 or newer). For Tomcat 9 or applications using older Servlet APIs, change `jakarta.servlet.*` imports to `javax.servlet.*` and compile against the matching API. Do not package both Servlet namespaces simultaneously in one application.

The application needs a state management component. Abbreviated example:

```java
package com.example.ops;

import java.util.concurrent.atomic.AtomicReference;

public final class HealthState {
    public enum Phase {
        STARTING, READY, NOT_READY, STOPPING, FAILED
    }

    private static final AtomicReference<Phase> PHASE =
            new AtomicReference<>(Phase.STARTING);

    private HealthState() {}

    public static void starting() { PHASE.set(Phase.STARTING); }
    public static void ready() { PHASE.set(Phase.READY); }
    public static void notReady() { PHASE.set(Phase.NOT_READY); }
    public static void stopping() { PHASE.set(Phase.STOPPING); }
    public static void failed() { PHASE.set(Phase.FAILED); }

    public static boolean isStartupComplete() {
        Phase phase = PHASE.get();
        return phase == Phase.READY
                || phase == Phase.NOT_READY
                || phase == Phase.STOPPING;
    }

    public static boolean isReady() {
        return PHASE.get() == Phase.READY;
    }

    public static boolean isLive() {
        return PHASE.get() != Phase.FAILED;
    }
}
```

`HealthState` is an illustrative in-memory state holder for the application. If this class is placed in Tomcat's shared classloader, the `static` field may be shared across multiple Contexts; when each application needs independent readiness, place the class in each application's `WEB-INF/classes` or manage state per Context. When an application runs multiple instances, each process maintains its own state.

## 6. Marking the Application Ready After Initialization

An application should transition to `READY` only after all components mandatory for requests have initialized successfully. A `ServletContextListener` can invoke the application's bootstrap and manage state:

```java
package com.example.ops;

import com.example.bootstrap.ApplicationBootstrap;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        HealthState.starting();
        try {
            ApplicationBootstrap.initializeRequiredComponents(
                    event.getServletContext());

            if (ApplicationBootstrap.canServeRequests()) {
                HealthState.ready();
            } else {
                HealthState.notReady();
            }
        } catch (Exception exception) {
            HealthState.failed();
            throw new IllegalStateException(
                    "Application initialization failed", exception);
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        HealthState.stopping();
    }
}
```

`ApplicationBootstrap` is an application class to be implemented around truly mandatory components. The code illustrates the integration idea, not a built-in Tomcat API; it assumes synchronous bootstrap coordinates all essential initialization. If the application also has `load-on-startup` servlets, other listeners, or critical asynchronous tasks running after bootstrap, do not transition to `READY` immediately inside this listener. Keep `NOT_READY`/`STARTING` and signal `ready()` from the final initialization step once all mandatory components complete. Never mark ready as soon as the JVM launches or merely because `contextInitialized` was called.

With asynchronous initialization, keep the `STARTING` state until bootstrap finishes and transition state thread-safely. If a dependency is temporarily unavailable while the application can run in degraded mode, transition to `NOT_READY` or `READY` according to the defined serving policy. Once the dependency recovers, a background monitor can update state back to `READY` without restarting the JVM.

## 7. Integrating with Kubernetes and Container Orchestrators

Kubernetes provides three probes with corresponding semantics:

- `startupProbe`: gives the application an adequate startup window. While the startup probe has not yet succeeded, Kubernetes does not execute liveness and readiness probes.
- `readinessProbe`: when failing, the Pod is removed from Service endpoints for new traffic; the container continues running.
- `livenessProbe`: when consecutive failures exceed the threshold, kubelet restarts the container per restartPolicy.

Example HTTP probe configuration for an application with Context path `/orders`:

```yaml
startupProbe:
  httpGet:
    path: /orders/health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /orders/health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1

livenessProbe:
  httpGet:
    path: /orders/health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Numbers are illustrative only. `failureThreshold × periodSeconds` on the startup probe must cover the longest expected startup duration, including JVM startup, WAR deployment, framework initialization, and mandatory components. Do not set the threshold too low, causing slow-starting applications to restart in a loop. Readiness can poll more frequently because it gates traffic; liveness should be tolerant enough to avoid restarts from an isolated latency spike.

If the startup probe checks pure initialization state, readiness can continue checking mandatory dependencies afterward. If the readiness endpoint is reused as the startup probe, understand that a dependency keeping readiness unready will also hold liveness back until startup passes or exhausts its threshold. Endpoint choice must match how the application recovers when dependencies start slowly.

Kubernetes HTTP probes treat status codes from `200` to `399` as success. Therefore health endpoints should return `200` or `503` directly without redirects. Probes must be reachable over the right port and context path; NetworkPolicy or security settings must not inadvertently block kubelet checks.

## 8. Integrating with Load Balancers and Reverse Proxies

Beyond Kubernetes, HAProxy, Nginx, Apache HTTP Server, cloud load balancers, or deployment platforms may call health endpoints periodically. Health check configuration must point to the exact instance, port, and application. If Tomcat hosts multiple Contexts, checking a generic URL at root does not prove a specific business Context is ready.

Manual check example:

```bash
curl -i http://127.0.0.1:8080/orders/health/ready
curl -i http://127.0.0.1:8080/orders/health/live
```

To check from outside a proxy, use the public URL or backend address matching the topology. With multiple instances, inspect each backend individually and verify the load balancer removed `NOT_READY` instances from the pool.

A TCP health check only verifies the port accepts connections. It does not verify that the HTTP parser, Engine, Host, Context, or servlet processes requests successfully. Nor should `/manager/status` be treated as business readiness for individual applications; Manager is an administrative tool and requires separate protection.

Health endpoints usually need unauthenticated access so probes can call them reliably, yet must not expose internal details. Restrict access via management networks, firewalls, NetworkPolicy, or platform-appropriate authentication mechanisms. If a header/token is mandatory for health checks, ensure the load balancer supplies it securely and never logs tokens to public logs.

## 9. Checking Dependencies Without Overloading Systems

Readiness may include database, message broker, cache, or authentication service health if they are genuinely required to handle requests. However, do not open a new connection, run heavy queries, or call multiple external services on every single probe request. When probes run every few seconds across hundreds of instances, health checks themselves can create substantial load on dependencies.

A stable design typically uses a background health monitor:

1. A background task checks dependencies at a sensible cadence using short timeouts and bounded concurrency.
2. The task updates the latest status in thread-safe memory.
3. The readiness endpoint simply reads the cached status and returns an HTTP code quickly.
4. Consecutive failure thresholds and hysteresis/recovery windows prevent rapid state flapping during transient network jitter.

Do not rely on a `SELECT 1` check as sole proof of full database servability. A pool may be exhausted even while the database is alive; credentials may have expired; real transactions may be locked or timing out. Combine pool health, connection errors, and lightweight checks suited to the workload.

When an application has multiple dependencies, classify them into mandatory and optional. Mandatory dependencies can affect readiness. Optional dependencies should be monitored via separate metrics/alerts and affect readiness only if their absence makes primary requests unable to meet their contract. Avoid letting a non-critical auxiliary service take the entire instance out of traffic.

## 10. Overload, Draining, and Graceful Shutdown

Readiness is also useful when an instance must stop receiving new requests for maintenance or shutdown. Typical drain workflow:

1. Transition application state to `NOT_READY` or `STOPPING` so the readiness endpoint returns `503`.
2. Wait for the load balancer/orchestrator to update endpoint lists and stop routing new requests to the instance.
3. Wait for in-flight requests, async requests, WebSockets, or essential tasks to finish within the allowed window.
4. Stop Context/Connector/Tomcat process using the configured graceful shutdown mechanism.
5. Verify the process exits before the shutdown deadline; handle any remaining requests per timeout policy.

Do not wait until `ServletContextListener.contextDestroyed()` to flip readiness to false. That event fires while Context is already being destroyed, usually too late for the load balancer to remove the instance in time. Flip state beforehand via a lifecycle hook, pre-stop hook, or protected internal administrative endpoint.

In Kubernetes, a `preStop` hook can call an internal drain endpoint before the container receives its stop signal. `terminationGracePeriodSeconds` must cover endpoint propagation, request draining, and Tomcat shutdown. If too short, kubelet may forcefully terminate the container while requests are still running.

Tomcat exposes Connector management APIs such as `pause()`/`resume()` in certain configurations and versions to pause accepting new requests. This management mechanism can be used during drain after notifying the load balancer. Verify behavior for your specific Connector and version; pausing a Connector does not replace flipping readiness, handling existing keep-alive connections, or managing WebSockets/streaming.

If the application sits behind a reverse proxy, account for persistent connections as well. Clients or proxies may keep backend connections open longer than the health check interval. Draining must ensure new requests arriving on existing connections are handled per policy or rejected/closed cleanly once the instance stops serving traffic.

## 11. Load-Based Readiness and Avoiding State Flapping

An instance may still be processing requests while nearing thread pool, connection pool, or queue limits. Readiness can be used to shed traffic when an instance truly has no remaining capacity. However, flipping to `NOT_READY` on minor CPU spikes or brief queue bursts pushes extra traffic onto remaining endpoints and can trigger cascading overload.

If using load thresholds to drive readiness:

- Choose thresholds based on capacity testing and real metrics.
- Apply hysteresis: use a different threshold to transition to `NOT_READY` than to transition back to `READY`.
- Require the condition to persist over a time window or multiple consecutive samples.
- Enforce a cooldown before returning the instance to the pool.
- Ensure remaining instances have sufficient headroom capacity.

Readiness does not replace autoscaling, rate limiting, queue management, or backpressure. It only controls routing to an instance. If all instances go `NOT_READY` simultaneously, the service may be left with zero endpoints accepting requests; ensure proper alerts and fallback policies.

## 12. Monitoring and Troubleshooting

When health checks fail, inspect application state, Context, Connector, and downstream systems together:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Tomcat port open but readiness returns `503` | Context initializing, mandatory dependency unready, or application draining | Check application state, startup logs, dependency monitor, and Context deploy status |
| Startup probe fails repeatedly | Startup threshold too short, slow bootstrap, or Context deploy error | Measure startup time, inspect Catalina/app logs, and verify endpoint context path |
| Readiness fails while liveness passes | Instance alive but unable to serve per contract (e.g., mandatory DB disconnected) | Check dependencies, pools, maintenance state, and degradation policy |
| Liveness fails causing Pod restart loops | Liveness overly sensitive, health servlet starved of threads, or app genuinely hung | Check Pod events, thread dumps, thread pools, GC pauses, and probe timeouts |
| Probe gets `302` yet instance marked healthy | Endpoint redirects to login or proxy rewrites URL | Expose non-redirecting health route and verify actual status code |
| Instance marked ready before cache loads | State flipped too early or critical bootstrap step omitted | Move cache load into startup coordinator and mark ready only after completion |
| All instances pulled from load balancer | Readiness checks a shared failing dependency or thresholds are too strict | Identify truly mandatory dependencies, degraded serving options, and spare capacity |
| Instance still receives requests after shutdown begins | Load balancer not updated, persistent keep-alive connections, or incomplete drain | Check deregistration time, backend connections, pre-stop, and Connector pause |

Record metrics for `READY`/`NOT_READY` instance counts, startup duration, liveness restart counts, drain duration, active requests, busy threads, active/idle DB connections, and dependency errors. Pair health transition logs with timestamps to understand why an instance changed state.

Do not expose sensitive details in health endpoint responses. Details like dependency names, exceptions, and connection URLs belong in controlled internal logs/metrics; public endpoints should return concise status only.

## 13. Production Implementation Checklist

- Separate startup, readiness, and liveness endpoints or an equivalent clear model.
- Place health endpoints inside the right Context and verify them after deployment.
- Mark readiness true only once mandatory components finish initializing.
- Liveness detects only unrecoverable internal faults; never couple directly to databases or external APIs.
- Readiness depends only on dependencies genuinely required by the request contract.
- Check dependencies via a background monitor with cached state; avoid per-probe load.
- Return `200` on pass and `503` on fail; never redirect or let auth inadvertently block probes.
- Set timeouts, periods, and failure thresholds based on observed startup time and latency.
- Use a startup probe for slow-starting applications; prevent liveness restarts during legitimate bootstrap.
- Flip readiness to false prior to drain/shutdown and wait for active requests to finish.
- Protect endpoints and avoid leaking internal metadata.
- Track ready instance counts, restarts, startup times, probe failures, and dependency states.
- Test dependency outages, Context deploy failures, thread pool exhaustion, and draining shutdowns.

Readiness, liveness, and startup are three distinct signals for managing a Tomcat application's serving lifecycle. When application state updates at the right moment, health endpoints reflect true serving capacity, and load balancers/orchestrators act on the right signals, systems can pull unhealthy instances from traffic, detect hung processes, and shut down gracefully without unnecessary restarts.
