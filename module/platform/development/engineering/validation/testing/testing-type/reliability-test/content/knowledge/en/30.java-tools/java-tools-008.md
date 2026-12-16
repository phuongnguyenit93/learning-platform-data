# Spring Boot Health, Readiness, and Shutdown in Test Scenarios

In reliability testing, a Spring Boot application must communicate three distinct facts to the orchestration platform: whether the process is still alive, whether the instance is ready to accept traffic, and whether the application can stop without corrupting in-flight requests. These three questions correspond to liveness, readiness, and graceful shutdown. Using a single health check for all three goals can cause mistaken restarts during transient dependency errors, route traffic to uninitialized instances, or sever transactions mid-rollout.

Spring Boot Actuator provides health endpoints and dedicated health groups for liveness/readiness. Spring Boot also provides the Application Availability model to represent readiness state, along with graceful shutdown for embedded web servers. These capabilities must be tested under realistic conditions: slow or disconnected dependencies, prolonged startup, overload, rolling deployments, and in-flight requests receiving shutdown signals.

This lesson covers configuring and verifying health endpoints, distinguishing startup/liveness/readiness, testing Kubernetes or load balancer behavior, and verifying graceful shutdown. The emphasis is on evidence from the application and user perspectives: is new traffic routed properly, do in-flight requests finish within deadlines, and does data remain consistent after an instance stops?

## 1. Three Distinct Operational Questions

**Liveness** answers: is the process still in a state where it can keep running? If liveness fails repeatedly, the orchestration platform typically restarts the container or process. Liveness should reflect severe internal failures such as a deadlocked application or an unrecoverable runtime state.

**Readiness** answers: should this instance receive new traffic right now? If readiness fails, the orchestration platform typically stops routing new traffic to the instance. The process keeps running so it can finish initialization, recover, or complete shutdown.

**Graceful shutdown** answers: when an instance must stop, how does it stop accepting new requests and handle in-flight requests? The goal is withdrawing the instance from service cleanly, allowing active work to finish within a deadline, and stopping background resources according to lifecycle order.

| Mechanism | Meaning | Typical Orchestration Action | Should Not Be Used To |
|---|---|---|---|
| Startup probe | Has the application finished starting? | Wait on startup before applying liveness/readiness | Evaluate long-term health |
| Liveness | Can the process still keep running? | Restart after consecutive probe failures | Report every external dependency error |
| Readiness | Can the instance safely receive traffic? | Remove instance from endpoint/service routing | Automatically restart processes |
| Graceful shutdown | Does the instance stop cleanly? | Drain traffic, finish in-flight requests, then exit | Replace durability checks and data reconciliation |

An endpoint returning HTTP 200 proves only that the check itself passed. It does not prove every business journey works. Explicitly define what each health indicator measures and test both endpoints and real requests.

## 2. Spring Boot Actuator and the Health Endpoint

Spring Boot Actuator provides management and observability endpoints, where the health endpoint is commonly exposed at `/actuator/health` when web exposure is configured appropriately. The health endpoint aggregates the status of the application and registered `HealthIndicator` beans.

Common statuses include:

- **UP:** checked component meets the indicator's criteria.
- **DOWN:** checked component is not functioning.
- **OUT_OF_SERVICE:** component should not receive traffic.
- **UNKNOWN:** status cannot be determined.

The aggregate health endpoint may include multiple indicators such as database, disk space, broker, or custom checks. While useful for dashboards, not every indicator belongs in liveness or readiness. Configure each health group purposefully.

A minimal configuration enables Actuator and exposes only necessary endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
~~~

This example illustrates structure only. In real systems, apply authentication, network policies, and appropriate detail-visibility rules. Health endpoints can leak dependency names, topologies, or configuration errors if details are exposed to unauthorized callers.

Avoid exposing all management endpoints solely to support probes. Enable only needed endpoints and verify they do not expose sensitive operational details.

## 3. Liveness and Avoiding Dependency-Induced Restart Storms

Liveness should focus on the application process's own ability to keep running. If a database temporarily drops connections, the process does not necessarily need to restart. If all pods mark liveness `DOWN` because of a database outage, Kubernetes may restart all pods simultaneously. Restarts add connection storms, startup load, and recovery overhead onto an already struggling database, worsening the outage.

An important principle is keeping remote dependencies—such as databases, message brokers, payment providers, or external APIs—out of liveness in ways that make their failures restart the app. Handle dependency errors via timeouts, circuit breakers, bounded retries, fallbacks, readiness, or degraded modes.

Liveness can detect internal issues such as:
- Application threads or event loops no longer making progress.
- Unrecoverable runtime state.
- Core in-process components corrupted and unable to serve requests.
- A wedged application state where a restart is the designed recovery path.

However, a health indicator that inspects too deeply or waits on locks can itself hang and cause false negatives. Liveness checks must be lightweight, fast, time-bounded, and independent of resources contested by ordinary requests.

### Testing liveness

1. Start the application and confirm liveness is `UP`.
2. Disconnect the database or broker in the test environment.
3. Verify liveness still reflects process state rather than going `DOWN` merely due to dependency loss.
4. Verify readiness and affected journeys respond per policy.
5. Restore the dependency and confirm the app continues serving without mass restarts.
6. In a separate scenario, induce a controlled internal failure to verify liveness fails when the process truly cannot run.

Pass criteria require that dependency errors do not trigger unnecessary restarts while severe internal faults are still detected per policy.

## 4. Readiness and Traffic Admission Decisions

Readiness represents an instance's ability to accept new requests. An application may have opened its port yet still be loading config, running migrations, warming critical caches, or connecting to a mandatory dependency. During that window, readiness should be `REFUSING_TRAFFIC`.

Once ready, state transitions to `ACCEPTING_TRAFFIC`. When the instance prepares to stop, readiness transitions back to `REFUSING_TRAFFIC` so routing systems stop sending new requests.

Readiness does not necessarily need to fail whenever an optional dependency fails. If the app still serves core journeys via degraded mode, keeping the instance ready makes sense. If a mandatory dependency required for all safe requests is unavailable, readiness can transition to `OUT_OF_SERVICE` to pull the instance from traffic.

A readiness policy should define:
- Mandatory initialization conditions before receiving traffic.
- Which dependencies are essential for requests routed to the instance.
- Which optional dependencies have fallbacks and should not mark the instance unready.
- Behavior when only a subset of features is unavailable.
- When readiness transitions at the start of draining.
- Conditions for returning to `ACCEPTING_TRAFFIC` after recovery.

Do not use readiness as a mirror of a system-wide health dashboard. It is an admission decision for a specific instance. If a dependency affects only one route, returning a degraded response on that route may be better than pulling the entire instance out of service.

## 5. ApplicationAvailability and Readiness State in Spring Boot

Spring Boot provides the Application Availability model to represent liveness and readiness states. You can query state via `ApplicationAvailability` and publish `AvailabilityChangeEvent` events to transition state as the application enters or leaves traffic-serving conditions.

Two commonly used state enums:

- `LivenessState.CORRECT` and `LivenessState.BROKEN`.
- `ReadinessState.ACCEPTING_TRAFFIC` and `ReadinessState.REFUSING_TRAFFIC`.

Example transitioning readiness to refuse traffic when an instance needs to drain:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public final class TrafficDrain {
    private final ApplicationContext context;

    public TrafficDrain(ApplicationContext context) {
        this.context = context;
    }

    public void refuseNewTraffic() {
        AvailabilityChangeEvent.publish(
            context,
            this,
            ReadinessState.REFUSING_TRAFFIC
        );
    }
}
~~~

This example illustrates event publishing; in real applications, place state transitions inside appropriate lifecycle hooks or orchestration points, and ensure no unauthenticated public endpoint lets arbitrary callers toggle readiness.

Read current state using `ApplicationAvailability`:

~~~java
ReadinessState state =
    applicationAvailability.getReadinessState();
~~~

Do not verify only the state variable in a unit test. Confirm the readiness health group reflects that state over HTTP and that the orchestrator actually stops routing traffic to the instance.

## 6. Configuring Liveness and Readiness Health Groups

With Spring Boot Actuator, enable probe health groups to expose dedicated endpoints for liveness and readiness. Example:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Exact properties and behavior must be checked against your Spring Boot version. When probes are enabled, health groups are typically served at:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

If `add-additional-paths` is supported and enabled, Spring Boot can also expose short probe paths on the main application port:

~~~text
/livez
/readyz
~~~

Serving probes on the main port prevents cases where the management port stays alive while the user-facing HTTP connector has failed. Test the actual deployed paths and environment routing; never assume endpoints exist merely because the Actuator dependency was added.

In the example, the `readiness` group includes `db` assuming the database is mandatory for serving core requests. If the app supports a degraded mode reading from replicas or pausing one feature, reconsider putting every dependency into readiness. Choose indicators matching the instance's serving contract.

## 7. HealthIndicator and Dependency Checks

A custom `HealthIndicator` represents the state of an internal component or dependency. For MVC/blocking apps, implement `HealthIndicator`; for reactive apps, consider `ReactiveHealthIndicator` to avoid blocking the event loop.

Minimal example:

~~~java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component
public class QueueHealthIndicator implements HealthIndicator {
    private final QueueClient queueClient;

    public QueueHealthIndicator(QueueClient queueClient) {
        this.queueClient = queueClient;
    }

    @Override
    public Health health() {
        boolean reachable = queueClient.isReachable();
        if (reachable) {
            return Health.up().build();
        }
        return Health.down().withDetail("reason", "queue_unreachable").build();
    }
}
~~~

In real applications, refine this check: enforce timeouts, avoid generating significant load, never leak secrets via exceptions, and never hold threads long. Avoid running heavy queries or fan-out external API calls on every probe.

Distinguish clearly:
- **Dependency health:** whether the dependency passes the probe.
- **Application readiness:** whether the instance can accept traffic per contract.
- **Business capability:** whether a specific journey can complete.

A queue may be `DOWN` while the app remains ready if notifications can be safely deferred. A database may be `UP` while transactions fail due to pool exhaustion or constraint errors. Health indicators do not replace synthetic transactions or business tests.

## 8. Kubernetes Startup, Liveness, and Readiness Probes

Kubernetes offers three commonly used probes:

- **Startup probe:** gives the application time to initialize; liveness and readiness remain inactive until the startup probe succeeds.
- **Liveness probe:** after configured consecutive failures, kubelet restarts the container.
- **Readiness probe:** on failure, the Pod is removed from Service traffic endpoints.

Illustrative manifest example:

~~~yaml
startupProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  failureThreshold: 30

livenessProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 1
~~~

This is a structural illustration, not a universal default. Startup probes must allow sufficient time for real startup duration. Liveness must avoid tight timeouts that cause restarts under transient load spikes. Readiness must detect instances unable to safely accept traffic without flapping over brief isolated blips.

Important note: if sharing the readiness endpoint as the startup probe, that endpoint must report `UP` only after startup completes. Some apps need a separate startup health group or distinct initialization condition. Choose an endpoint accurately reflecting the startup milestone.

### Testing Kubernetes behavior

- Confirm the Pod stays unready during application initialization.
- Confirm the startup probe permits slow startup without premature liveness restarts.
- Fail readiness and observe the Pod removed from endpoints.
- Fail liveness in a controlled manner and observe restart counts climb per policy.
- Restore conditions and confirm the Pod returns to Ready.
- Verify rolling updates never drop total capacity excessively as Pods sequentially leave traffic.

Do not check only localhost HTTP responses. Observe Pod conditions, `EndpointSlice`/Service endpoints, restart counts, and actual requests through Services or ingress.

## 9. Selecting Health Group Contents by Architecture

Applications often have multiple dependency groups. Not all belong in readiness. Classify them:

| Dependency | Liveness | Readiness | Behavior on Failure |
|---|---|---|---|
| Primary database for all writes | No | Possibly, if no safe core path remains | Read-only mode or reject writes |
| Recommendation service | No | Usually no | Disable recommendations or use defaults |
| Payment provider | No | Depends on instance scope and served features | Pending state, compatible fallback, or reject payments |
| Message broker for notifications | No | Usually no if durable queue exists | Defer notifications |
| Identity provider | No | Depends on safe local token verification | Reject sensitive operations if unverifiable |
| Local configuration loaded | Possibly internal condition | Yes if missing config makes requests unsafe | Refuse traffic |
| Thread pool or event loop stuck | Possibly via internal detector | Possibly | Restart or pull instance depending on cause |

If the readiness group includes the database and the database fails, the entire instance leaves traffic even if cached read features remain safe. That may be right if all routed requests require the database; otherwise, it may be overly strict. Evaluate against actual routes and contracts.

Avoid circular health checks: readiness calling another service, which calls back to this app's readiness, or probes traversing the exact failing path. Health checks should inspect components at clean boundaries without forming dependency cycles.

## 10. Testing Readiness State in Spring Boot

You can test availability state using a Spring context test and verify the health endpoint. Test skeleton example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReadinessStateTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    ApplicationAvailability availability;

    @Test
    void refusesTrafficWhenReadinessChanges() {
        AvailabilityChangeEvent.publish(
            context,
            this,
            ReadinessState.REFUSING_TRAFFIC
        );

        assertThat(availability.getReadinessState())
            .isEqualTo(ReadinessState.REFUSING_TRAFFIC);
    }
}
~~~

This example tests state inside the context. Add HTTP assertions against the readiness health group, verify non-ready responses (commonly mapping `OUT_OF_SERVICE`/`DOWN` to HTTP 503 per health status mapping), and re-verify after transitioning back to `ACCEPTING_TRAFFIC`.

Cases to include:
1. After startup completes, readiness transitions to `ACCEPTING_TRAFFIC`.
2. Before startup completes, readiness refuses traffic.
3. Publishing `REFUSING_TRAFFIC` causes the readiness endpoint to report unavailable.
4. On recovery and publishing `ACCEPTING_TRAFFIC`, the endpoint returns `UP`.
5. An optional dependency failure does not fail readiness if degraded mode satisfies the contract.
6. An essential dependency failure fails readiness when the instance can no longer process safely.
7. Probe endpoints respond within timeout and are not blocked by slow health indicators.

If tests mutate availability state on a shared Spring context, reset state afterward or use an isolated context so other tests are unaffected.

## 11. Testing Slow Startup and Dependency Initialization

Startup can be slow due to migrations, config loading, cache warming, broker connections, or schema checks. If liveness starts too early, containers may be restarted before finishing initialization.

Scenario:
- Introduce a controlled startup delay in the test environment.
- Confirm the process is running while readiness is not yet `ACCEPTING_TRAFFIC`.
- Verify the startup probe stays within budget and liveness does not restart the container.
- Let startup finish.
- Confirm readiness turns `UP` and the instance joins endpoints.
- Test a startup exceeding the threshold to verify the platform handles failure per policy.

Record:
- Duration from process start to `ApplicationReadyEvent`.
- Duration from `ApplicationReadyEvent` to readiness `UP`.
- Duration from readiness `UP` to first request served via the Service.
- Failed probe counts and restart counts.
- Initialization errors if startup fails to finish.

Do not mark readiness `UP` merely because the Spring context was created. Applications may still need to load data, keys, or schema checks before serving traffic.

## 12. Testing Failing Dependencies and Degraded Readiness

A common scenario is an optional dependency failing while the application can still serve critical features. Verify health groups do not pull the entire Pod out of traffic unnecessarily.

Examples:
- Recommendation service fails: liveness stays `UP`; readiness stays `UP` if product pages can omit recommendations; recommendation routes return a fallback.
- Payment provider fails: readiness depends on design. If the instance still serves reads and creates pending requests safely, it can stay ready; if every routed request requires live payment, readiness may fail or separate routing may be needed.
- Write database fails: readiness may fail if no safe core journey remains; if read-only mode is supported, clarify whether readiness means accepting read traffic or all traffic.

Importantly, Pod readiness is typically a binary signal for overall routing. It cannot express every nuance of a multi-route app. For degraded service, combine readiness with response semantics and per-journey SLIs.

## 13. Graceful Shutdown in Spring Boot

Graceful shutdown lets the embedded web server stop accepting new connections or requests while giving active requests a window to complete. Spring Boot supports graceful shutdown for common embedded servers when configured.

Typical configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
~~~

When `ApplicationContext` closes, Spring manages component lifecycles and the web server shuts down gracefully. `timeout-per-shutdown-phase` caps the wait per lifecycle phase; consult your Spring Boot version's docs and account for all phases in the shutdown budget.

Graceful shutdown does not automatically finish all background work. Executors, scheduled jobs, message listeners, consumers, and async tasks need dedicated shutdown policies: stop accepting new work, complete or nack in-flight messages, commit/ack at the right moment, and close resources.

### Conditions to verify

- New requests are not routed to draining instances.
- In-flight requests have time to finish within bounds.
- Requests exceeding the shutdown deadline follow an explicit policy.
- Transactions and messages are not acknowledged prior to commit.
- Connection pools, executors, and listeners stop in proper order.
- The instance exits before the platform sends a forced kill signal.
- After restart, unfinished work can be retried safely.

## 14. Readiness Before Shutdown and Traffic Draining

When draining starts, readiness should transition to `REFUSING_TRAFFIC` so routing layers stop sending new requests. The app then waits for routing updates to propagate and lets in-flight requests complete.

In Kubernetes, when a Pod enters `Terminating`, readiness and `EndpointSlice` update during termination. Routing propagation is not always instantaneous. A well-designed drain window may coordinate readiness, load balancers, `preStop` hooks, and `terminationGracePeriodSeconds`.

Conceptual sequence:

~~~text
Deployment / operator requests termination
        |
        v
Application enters REFUSING_TRAFFIC
        |
        v
Readiness probe fails
        |
        v
Service / ingress stops routing new traffic
        |
        v
In-flight requests drain
        |
        v
Spring Boot graceful web-server shutdown
        |
        v
Executors / listeners / resources stop
        |
        v
Process exits before termination deadline
~~~

Drain duration must fit inside the platform's termination grace period. If a `preStop` hook exists, hook execution typically consumes part of the termination budget as well. Leave margin for propagation, the longest permitted request, shutdown lifecycle phases, and safety buffer.

Do not insert a fixed sleep and assume traffic has stopped. Verify from load balancers or Service endpoints that the instance no longer receives new requests. If using keep-alive connections or HTTP/2 streams, inspect how servers and proxies handle open connections under your real configuration.

## 15. Kubernetes Termination Configuration and Time Bounds

A Pod can specify a termination wait budget:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: application
      ports:
        - containerPort: 8080
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

This snippet illustrates time budgeting only; a sleep hook does not by itself prove traffic drained. In real systems, `preStop` may call an authenticated drain endpoint or perform an environment-appropriate action. Ensure the hook does not add wait time outside the budgeted window.

For instance, an app shutdown timeout of 25 seconds with a 40-second termination grace period works only if remaining time suffices for `preStop`, propagation, and lifecycle phases. Measure actual timing rather than merely adding config numbers.

Kubernetes sends `SIGTERM` when starting container shutdown and `SIGKILL` once the grace period expires. If the app has not finished when `SIGKILL` arrives, requests or transactions may be severed mid-flight. Tests must confirm real shutdown durations fit within bounds without relying on an overly tight grace window.

## 16. Testing In-Flight Requests During Shutdown

A graceful shutdown test must have at least one active request in flight when the stop signal arrives. Stopping an idle app proves nothing about draining.

You can create a test-only endpoint simulating long-running work:

~~~java
@RestController
class ShutdownTestController {

    private final CountDownLatch entered;
    private final CountDownLatch release;

    ShutdownTestController(
        CountDownLatch entered,
        CountDownLatch release
    ) {
        this.entered = entered;
        this.release = release;
    }

    @GetMapping("/test/slow")
    String slowRequest() throws InterruptedException {
        entered.countDown();
        release.await();
        return "completed";
    }
}
~~~

This is a test-only fixture. Never expose barrier-control endpoints in production.

Test workflow:
1. Start the application on a random port.
2. Send a request to the slow endpoint and wait for the latch proving the handler was entered.
3. Trigger `ApplicationContext` close or `SIGTERM` from another coordination thread.
4. Verify readiness turns `REFUSING_TRAFFIC` and routing stops sending new requests.
5. Release the in-flight request before the shutdown deadline.
6. Verify the request receives its complete response.
7. Verify the process exits within the deadline.
8. Send a new request through routing and confirm it goes to a healthy instance or is rejected per policy.

Use real HTTP clients and servers in integration tests to verify network behavior. `MockMvc` can test controllers and health endpoints inside the context, but cannot prove the embedded server drains real connections.

## 17. Testing Shutdown Timeouts and Incomplete Requests

Not every request finishes before the shutdown deadline. Test scenarios where requests hang, dependencies become unresponsive, or background work exceeds allowed time.

Scenario:
- Start a request longer than the shutdown timeout.
- Initiate shutdown.
- Verify the server waits up to the configured limit.
- Verify the request is terminated or its connection closed per server behavior.
- Verify transactions do not partially commit or acknowledge messages before completion.
- Start a new instance and verify retries/reconciliation do not create duplicates.

Do not extend shutdown timeouts indefinitely to wait for all requests. Unbounded requests can block deployments. Enforce request deadlines, cancellation, and recovery handling for incomplete work.

For write HTTP requests, clients cannot tell whether an operation committed if the connection closes before a response arrives. Test idempotency keys or status queries so clients resolve outcomes instead of submitting duplicate transactions.

## 18. Shutdown of Message Listeners and Executors

Spring Boot's graceful web server shutdown focuses on requests entering via the embedded server. Message listeners and executors manage their own lifecycles.

For message consumers:
- Stop fetching new messages when shutdown begins.
- Wait for in-flight message processing to finish within deadline.
- ACK/commit offsets only after durable processing succeeds.
- If incomplete, let the broker redeliver per configured semantics.
- Verify redelivery does not create duplicate business effects.

For executors:
- Stop accepting new tasks.
- Wait for running tasks within deadline.
- Cancel unstarted queued tasks if policy dictates.
- Ensure cancelled tasks leave no corrupted partial state.
- Close connections, thread pools, and resources in order.

For scheduled jobs:
- Prevent new schedules from firing during shutdown.
- Define whether running jobs complete or checkpoint.
- Prevent two instances from running the same job across rolling deployments without locks or idempotency.

Tests should record in-flight tasks/messages, completions, retries, requeues, and final state. Never infer that all work drained purely from an `"ApplicationContext closed"` log line.

## 19. Testing Rolling Deployments and Capacity

During a rolling deployment, instances leave routing sequentially and are replaced. Proper health/shutdown settings on one Pod do not guarantee zero outage if multiple Pods drain simultaneously or remaining capacity falls short.

Verify:
- New version's readiness turns `UP` only after initialization completes.
- Old Pods transition to `REFUSING_TRAFFIC` before stopping request intake.
- `MaxUnavailable` and `MaxSurge` match remaining cluster capacity.
- `PodDisruptionBudget` reflects desired redundancy.
- Load balancers update endpoints within expected time.
- In-flight requests on old Pods complete or retry safely.
- New version maintains schema compatibility during the rollout window.
- No window occurs where all Pods are unready simultaneously.

Measure availability from the client perspective throughout deployment. Record Ready Pod counts, active serving endpoints, request success/error rates, latencies, and per-Pod drain durations. Test under high load too, because remaining capacity can saturate when part of the fleet exits service.

## 20. Testing Common Failure Cases

| Scenario | Expected Behavior | Evidence to Collect |
|---|---|---|
| Prolonged startup | Startup probe grants enough time; readiness stays non-`UP` | Startup duration, probe events, restart count |
| Temporary database failure | Liveness avoids mass restarts; readiness follows policy | Liveness/readiness, dependency errors, traffic |
| Optional dependency failure | Instance stays ready if core journeys still hold | Fallbacks, per-route SLIs, Pod endpoints |
| Wedged process | Liveness detects and orchestrator restarts | Probe failures, restart event, recovery time |
| Readiness enters `REFUSING_TRAFFIC` | Instance removed from routing | Availability state, `EndpointSlice`, request routing |
| Shutdown with active request | Request completes within bounds or handled safely | Request timeline, response, transaction state |
| Shutdown exceeds deadline | Process terminates per policy; operations retry safely | Shutdown duration, termination event, idempotency |
| Active message listener | ACK after commit or message redelivered | Delivery count, ack/offsets, business records |
| Management port alive while app port fails | Main-port probe detects failure if additional paths configured | Probe endpoint, app connector, management connector |
| Multiple Pods draining concurrently | Remaining capacity preserves SLOs | Ready replicas, ingress, latency, error rate |

Each case requires a workload, fault condition, stop thresholds, and recovery criteria. Never treat a single successful health endpoint call as sole proof.

## 21. Observations and Evidence to Collect

To analyze accurately, correlate Spring Boot, Kubernetes, and real traffic events on a shared timeline.

### Application signals

- `LivenessState` and `ReadinessState`.
- `AvailabilityChangeEvent` alongside transition timestamps.
- Health group statuses and response times.
- `ApplicationReadyEvent` and startup completion timestamp.
- Shutdown initiation, web server close, and `ApplicationContext` close.
- Active in-flight requests, executor tasks, and active message listeners.
- Exceptions, timeouts, and dependency errors during drain.

### Platform signals

- Pod phase and Pod conditions.
- Startup/liveness/readiness probe results.
- Restart counts and termination reasons.
- `EndpointSlice` or Service endpoint membership.
- `SIGTERM`, `preStop`, and termination durations.
- Ready replica counts and remaining capacity.

### User and business signals

- Which instances receive new requests.
- Request success, timeout, and connection reset rates.
- p50/p95/p99 latency.
- Committed, pending, failed, or unknown transactions.
- Messages ACKed, retried, or requeued.
- Drain duration and time to re-attain SLOs after deployment.

Use run IDs, pod names, instance IDs, request IDs, and transaction IDs to tie evidence together. Avoid putting high-cardinality identifiers into metric labels; keep details in access-controlled logs/traces.

## 22. Combined Configuration Example for a Spring Boot Service

The snippet below combines probe endpoints and graceful shutdown. Adapt to your Spring Boot version, embedded server, environment, and real readiness contract.

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
~~~

Kubernetes can configure matching startup, liveness, readiness, and termination grace period settings:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: service
      ports:
        - containerPort: 8080
      startupProbe:
        httpGet:
          path: /readyz
          port: 8080
        periodSeconds: 5
        failureThreshold: 30
      livenessProbe:
        httpGet:
          path: /livez
          port: 8080
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /readyz
          port: 8080
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
~~~

In this example, readiness includes `db` assuming the database is mandatory. If the service supports a degraded mode when the database fails, reconsider including `db` in the readiness group. The 25-second shutdown timeout must also be reconciled against the 40-second termination grace period, `preStop` hooks, and real drain times.

Do not copy example config into production without checking:
- Your Spring Boot version supports the properties used.
- Endpoints are exposed on the intended port.
- Probe paths match application config.
- Readiness reflects the serving contract, not every dependency.
- Shutdown timeout covers requests and lifecycle phases while staying below the termination deadline.
- Security policies protect management endpoints.

## 23. End-to-End Testing Workflow

A test cycle can be divided into phases:

### Baseline
1. Start the application.
2. Record timestamps for process start, `ApplicationReadyEvent`, and readiness `UP`.
3. Send synthetic transactions through the Service/ingress.
4. Confirm liveness, readiness, and core journeys pass.

### Dependency failure
1. Inject a fault into an optional dependency.
2. Verify liveness remains `UP`.
3. Verify readiness and fallbacks follow policy.
4. Measure SLIs per journey.
5. Restore the dependency and confirm state converges.

### Process failure
1. Induce a controlled internal fault in the test environment.
2. Verify liveness fails per threshold.
3. Observe restart and startup probe behavior.
4. Confirm the instance receives traffic only after readiness turns `UP`.

### Graceful shutdown
1. Sustain a workload with short and long requests.
2. Initiate drain and transition readiness to `REFUSING_TRAFFIC`.
3. Confirm routing stops sending new requests to the instance.
4. Send `SIGTERM` or close context to trigger graceful shutdown.
5. Monitor in-flight requests, executors, and listeners.
6. Confirm the process exits within the termination grace period.
7. Reconcile unfinished transactions and messages.
8. Verify the service keeps meeting SLOs as sibling instances absorb load.

### Rolling deployment
1. Deploy a new version with initial readiness not yet met.
2. Confirm the new version receives traffic only after startup.
3. Drain old Pods sequentially.
4. Measure cluster-wide availability and latency.
5. Verify no requests or messages are lost/duplicated outside semantics.
6. Confirm all instances and features return to steady state.

## 24. Pass Criteria and Common Misconfigurations

A test passes when:
- Startup probes distinguish slow initialization from broken processes.
- Liveness reflects only internal faults requiring restarts.
- Readiness admits traffic only when the instance meets its minimum contract.
- Optional dependency errors do not drop the entire instance if degraded mode is safe.
- Essential dependency failures trigger configured readiness or rejection behavior.
- During drain, readiness refuses new traffic before the instance stops.
- In-flight requests complete within deadlines or are handled via safe retry/reconciliation.
- Executors and listeners shut down cleanly.
- Processes exit before the termination deadline.
- Rolling deployments maintain availability and capacity within thresholds.
- Application, platform, and business evidence reconcile cleanly.

Common mistakes:

| Mistake | Consequence | How to Detect |
|---|---|---|
| Putting database into liveness | Restart storm when database fails | Inject database outage and watch restart counts |
| Using aggregate health for readiness | Optional dependency marks Pod unready | Fail dependencies one by one and inspect endpoints |
| Missing startup probe | Slow-starting app gets restarted | Simulate cold start and monitor liveness |
| Probing only a separate management port | Probe stays green while app port drops traffic | Break app connector while keeping management port up |
| Readiness stays ready during drain | New traffic keeps hitting stopping Pod | Monitor request routing after `REFUSING_TRAFFIC` |
| Shutdown timeout exceeds grace period | Container gets `SIGKILL` mid-drain | Measure shutdown duration and termination reasons |
| Testing only with zero active requests | Fails to prove graceful handling | Use barrier/latch-held active requests |
| ACKing messages before commit | Message loss on shutdown | Stop consumer mid-processing and verify ledger |
| Missing idempotency | Retries after connection close create duplicates | Reconcile transaction IDs |
| Not testing rolling capacity | Outage when multiple Pods drain together | Run near-peak load during rollout |

## 25. Completion Checklist

- [ ] Startup, liveness, readiness, and graceful shutdown are clearly distinguished.
- [ ] Only needed Actuator health endpoints are enabled and exposed.
- [ ] Liveness is configured without external service dependencies.
- [ ] Readiness dependencies match the instance's serving contract.
- [ ] `ApplicationAvailability` and `ACCEPTING_TRAFFIC`/`REFUSING_TRAFFIC` transitions are tested.
- [ ] Health groups return expected statuses and HTTP codes.
- [ ] Probes on the main application port are tested if required by architecture.
- [ ] Slow startup, dependency failures, and process failures are tested separately.
- [ ] Readiness changes during drain are verified.
- [ ] In-flight requests during shutdown are tested.
- [ ] Shutdown timeouts and unknown-outcome requests are verified.
- [ ] Message listeners, executors, and scheduled jobs are tested.
- [ ] Spring lifecycle timeouts align with Kubernetes termination grace period.
- [ ] Rolling deployments are tested under representative load.
- [ ] Requests, transactions, messages, and final states reconcile cleanly.
- [ ] Metrics, events, logs, probe results, and timelines are preserved for reconstruction.

Spring Boot health and shutdown signals govern instance lifecycles. Liveness protects against processes unable to keep running; readiness controls whether an instance receives traffic; graceful shutdown lets instances withdraw from service cleanly. When all three mechanisms align with business contracts and are verified under dependency failures, startup delays, active requests, and rolling deployments, systems can recover and deploy without causing unnecessary outages or corrupting transaction state.
