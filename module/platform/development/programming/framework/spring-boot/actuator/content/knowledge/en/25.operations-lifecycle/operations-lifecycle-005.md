# Tracking AvailabilityChangeEvent across the application lifecycle

A running Java process does not mean it is ready to receive requests. An application may be loading data, draining from a load balancer, or experiencing an internal failure from which it cannot recover on its own. Spring Boot represents these decisions using availability states and publishes `AvailabilityChangeEvent` when updating state.

Tracking events helps correlate what happens inside the application with readiness probes, liveness probes, deployment logs, and external routing behavior. This lesson guides you through reading the two state types properly, logging events lightweightly, and verifying their effect through Spring Boot Actuator.

## 1. Distinguishing liveness and readiness

Spring Boot has two commonly used state groups:

| State type | Value | Operational meaning |
|---|---|---|
| `LivenessState` | `CORRECT` | Internal state allows the application to operate or recover on its own |
| `LivenessState` | `BROKEN` | An internal error prevents the application from self-recovering under the chosen policy |
| `ReadinessState` | `ACCEPTING_TRAFFIC` | The application is willing to receive traffic |
| `ReadinessState` | `REFUSING_TRAFFIC` | The application is not yet or no longer willing to receive traffic |

Liveness and readiness are two different dimensions. An instance can be `CORRECT` yet `REFUSING_TRAFFIC`, for instance when the context has initialized while runners are still loading required data.

Do not mark liveness `BROKEN` merely because an external service is temporarily failing. Restarting many instances rarely fixes a shared database that is down and can make recovery harder. Choose readiness, fallbacks, or error-handling mechanisms based on the true role of the dependency. [Application availability guide](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html)

Availability state is internal to each instance. It does not assert that the entire cluster is healthy, that every request will succeed, or that every dependency is working.

## 2. Role of AvailabilityChangeEvent

`AvailabilityChangeEvent<S>` carries a state of type `AvailabilityState`. Components can publish the event to update state; other components listen to record or react. The API provides `getState()` and `publish(...)` methods. [AvailabilityChangeEvent API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html)

The coordination flow can be pictured as:

```mermaid
flowchart LR
    A[Application lifecycle or policy] --> B[AvailabilityChangeEvent]
    B --> C[ApplicationAvailability]
    B --> D[Logging or telemetry listener]
    C --> E[Availability health indicator]
    E --> F[Readiness or liveness probe]
    F --> G[Routing or restart infrastructure]
```

The diagram depicts responsibilities, not a mandated call order across all listeners.

Publishing an event does not directly send commands to Kubernetes or a load balancer. Infrastructure must read probes or have an appropriate integration before taking action per its configuration.

Nor is this a distributed event bus. Publishing on instance A's context does not automatically update availability inside instance B.

## 3. Tracking typical startup milestones

In a successful startup following the Spring Boot lifecycle:

```text
Context is refreshed
  → ApplicationStartedEvent
  → AvailabilityChangeEvent: LivenessState.CORRECT
  → ApplicationRunner and CommandLineRunner
  → ApplicationReadyEvent
  → AvailabilityChangeEvent: ReadinessState.ACCEPTING_TRAFFIC
```

This order is documented by Spring Boot in its application events list. It explains why `ApplicationStartedEvent` does not yet mean runners have completed. [Application events order](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

An interpretation table:

| Phase | Liveness | Readiness | What to understand |
|---|---|---|---|
| Initializing | Not yet considered live | Not ready | HTTP probes may not be reachable yet |
| Context initialized, startup tasks running | `CORRECT` | `REFUSING_TRAFFIC` | Process can continue completing startup |
| Normal startup completed | `CORRECT` | `ACCEPTING_TRAFFIC` | Ready under default lifecycle |
| Runtime policy temporarily drains instance | May remain `CORRECT` | `REFUSING_TRAFFIC` | Waiting for recovery condition or further orchestration |

Do not assume you will receive an event for every default initial state. A value returned by the API before an event of that type occurs is not proof that a corresponding event existed in logs.

If startup throws an error before the ready phase, do not expect the complete success sequence. Inspect `ApplicationFailedEvent` and exception logs rather than searching for a readiness event the lifecycle never reached.

## 4. Writing a lightweight listener for recording

Example of a bean tracking both liveness and readiness:

```java
package com.example.checkout;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.AvailabilityState;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class AvailabilityEventLogger {
    private static final Logger log =
            LoggerFactory.getLogger(AvailabilityEventLogger.class);

    @EventListener
    public void onAvailabilityChange(AvailabilityChangeEvent<?> event) {
        AvailabilityState state = event.getState();

        if (state instanceof LivenessState) {
            log.info("availability type=liveness state={} eventTime={}",
                    state, event.getTimestamp());
        }
        else if (state instanceof ReadinessState) {
            log.info("availability type=readiness state={} eventTime={}",
                    state, event.getTimestamp());
        }
    }
}
```

The listener reads the event payload directly. It does not need to call a database or HTTP endpoint to look up the state just announced.

`eventTime` is the application event timestamp, not a duration. To calculate elapsed time between states in the same process, use a separate timing mechanism and define clear start/end points.

Do not log the entire event source or exception objects without knowing what they contain. Logging state, type, and instance identification already managed by the logging system is usually sufficient for lifecycle correlation.

### Listeners are not places for long tasks

By default, application event listeners typically execute synchronously on the publishing thread. A listener making a slow network call can delay startup, shutdown, or the state transition itself. [Notes on application listeners](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

Keep listeners short, avoid throwing exceptions from telemetry operations, and do not perform unbounded retries. If processing is offloaded to the background, design queues, limits, and shutdown behavior; do not assume completion order remains identical to synchronous handling.

## 5. When only one state type matters

You can declare a specific generic type:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ReadinessEventListener {
    @EventListener
    public void onReadinessChange(
            AvailabilityChangeEvent<ReadinessState> event) {
        ReadinessState state = event.getState();
        // Lightweight state recording or forwarding to designed telemetry.
    }
}
```

This example is an alternative to the general listener when requirements concern readiness only. You do not need both registered to log the same message twice.

The event carries a newly published state, yet the application can republish the same state. Therefore “events received” does not necessarily equal “transitions from ready to unready.” If you need to count transitions, compare against the previous state per type and clearly define first-time handling.

## 6. Reading current state with ApplicationAvailability

Listeners suit tracking the event stream. When checking state at a point in time, inject `ApplicationAvailability`:

```java
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.stereotype.Service;

@Service
public class AvailabilityReader {
    private final ApplicationAvailability availability;

    public AvailabilityReader(ApplicationAvailability availability) {
        this.availability = availability;
    }

    public LivenessState liveness() {
        return availability.getLivenessState();
    }

    public ReadinessState readiness() {
        return availability.getReadinessState();
    }
}
```

This interface also allows retrieving the most recent event by type via `getLastChangeEvent(...)`; the result can be `null` if no corresponding event has been received. It does not retain a full history of every change. [ApplicationAvailability API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/availability/ApplicationAvailability.html)

Do not assume another listener has already updated every state store before your listener runs. Inside an event handler, the payload is the direct source of truth for that notification. When a current snapshot is needed outside a callback, read `ApplicationAvailability` per normal lifecycle.

Notably, inside an `ApplicationReadyEvent` listener, readiness may not yet be `ACCEPTING_TRAFFIC`, because the corresponding availability event is published after that milestone. Avoid using wrong ordering assumptions to report a non-existent readiness error.

## 7. Publishing readiness changes by application policy

An internal component can publish state using the provided API:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class ReadinessPublisher {
    private final ApplicationContext applicationContext;

    public ReadinessPublisher(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void refuseTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.REFUSING_TRAFFIC);
    }

    public void acceptTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.ACCEPTING_TRAFFIC);
    }
}
```

The code only illustrates the event-publishing mechanism; it does not itself decide when calling those two methods is permitted. Do not arbitrarily expose these methods as public management APIs.

A reasonable policy example: an instance temporarily stops accepting new work to handle a recoverable internal condition, then resumes only after necessary conditions stabilize. Resuming must ensure the instance is not in a drain/shutdown phase and other mandatory conditions remain satisfied.

Publishing readiness does not automatically cancel in-flight requests and does not automatically block direct HTTP requests to the instance. Routers or orchestrators must observe the signal, update targets, and apply policy. Clients bypassing the routing layer can continue calling the instance address.

## 8. Avoiding components overwriting each other's decisions

If component A publishes `REFUSING_TRAFFIC` for maintenance while component B publishes `ACCEPTING_TRAFFIC` because a cache recovered, B can undo A's maintenance intent.

`ApplicationAvailability` is not an aggregator that automatically understands every unready reason in the application. You need a single coordinating owner, or health indicators combined into a health group if that fits the model.

A composite readiness policy can be based on:

```text
Allow accepting traffic when:
  startup has completed
  AND not in maintenance mode
  AND not shutting down / draining
  AND mandatory serving conditions are met
```

Protect this rule against races between recovery tasks and shutdown. Do not let a late recovery callback return a closing instance to traffic-accepting state.

Also avoid publishing events in a tight loop just because a signal flaps. Use thresholds, stabilization windows, or appropriate debouncing at the decision maker; listeners should only observe the outcome.

## 9. Handling mandatory initialization at the right milestone

If required data must be ready before the application accepts requests, `ApplicationRunner` or `CommandLineRunner` is usually the clear place to complete that startup work. The default lifecycle only advances to ready after runners.

A common misconception:

```text
ApplicationReadyEvent listener publishes REFUSING_TRAFFIC
  → expecting the app to stay unready until a background task finishes
```

Yet right after `ApplicationReadyEvent`, Spring Boot still publishes `ACCEPTING_TRAFFIC` per the default sequence. The just-published decision can be overwritten. Do not rely on this pattern to build a reliable startup gate.

If asynchronous warm-up after ready is truly required, design a dedicated readiness condition or orchestration mechanism aligned with the lifecycle. Verify using actual probes during the warm-up window, not merely logs inside a callback.

Do not use an availability listener to start a long startup task and block synchronously inside the listener; that obscures lifecycle milestones and stalls event delivery.

## 10. Observing via Actuator health probes

The project needs Actuator. You can enable health probe groups locally to verify:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      probes:
        enabled: true
```

Default URLs:

```text
GET /actuator/health/liveness
GET /actuator/health/readiness
```

Actuator reads availability to expose it through the corresponding health indicators. With default mappings and no other customizations, accepting readiness is usually `UP` and refusing readiness is `OUT_OF_SERVICE`; HTTP responses follow health mapping. [Health probes and application lifecycle](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Inspect both status code and JSON body. Authentication, path, and management port must match the environment's probe configuration; a `401` error is not a valid `REFUSING_TRAFFIC` state successfully read by a probe.

If the health group includes other indicators, the group may not be `UP` even when `ReadinessState` is accepting. Conversely, looking only at global `/actuator/health` does not tell you exactly which availability event just occurred.

When management port is separate, a successful probe on the management port does not prove the business port is accepting connections normally. Cross-check probe design and the application's actual network path.

## 11. External visibility can lag behind the event

These milestones differ:

```text
Application publishes REFUSING_TRAFFIC
  → probe is called on next check interval
  → infrastructure evaluates failure threshold per configuration
  → target list / routing table is updated
  → new traffic decreases or stops arriving at instance
```

There are latencies between milestones. Existing connections or in-flight requests may continue depending on server, proxy, and protocol behavior.

When testing drain, record application timestamps, probe results, and traffic hitting the instance. Do not treat the event log timestamp as proof that every router stopped sending requests instantaneously.

Without an orchestrator or load balancer consuming readiness, the event still updates internal state but creates no external routing policy.

## 12. Tracking during orderly shutdown

During supported shutdown, readiness can transition to refusing traffic while liveness stays valid. This matches the goal of taking the instance out of service rather than representing an internal fault requiring restart. Probes may also become unreachable once the HTTP server closes. [Availability during shutdown](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Explicit graceful shutdown configuration example:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`timeout-per-shutdown-phase` applies per shutdown phase and should not be interpreted as a single global deadline across all components. The environment's process termination budget must accommodate the entire flow.

Availability events do not replace graceful shutdown. You must coordinate policies for stopping new requests, waiting on in-flight requests, and process termination timing.

If a process is force-killed or the host loses power, listeners may not run and final logs may not flush. Do not use the absence of a shutdown event as proof the application is still alive; monitor external signals as well.

## 13. Turning events into useful operational data

A minimal observability set can include:

- State transition logs per instance, with timestamps and normalized reasons from the decision maker.
- Time from startup to ready under a clearly defined milestone.
- Count of transitions to refusing at runtime, distinguished from normal deployment milestones.
- Duration spent in non-accepting state.
- Probe status, active requests, and request rate for the same instance.

If adding metric tags, keep value sets bounded, such as state type or controlled reason categories. Do not put stack traces, exception messages, or request IDs into tags.

Events reflect only the instance publishing them; cluster-wide aggregation needs its own definition. For example, “two instances unready during a rolling deployment” differs from “all instances unready due to a shared dependency.”

Do not assume every transition to `REFUSING_TRAFFIC` warrants paging an incident. Base alerts on impact, duration, remaining ready instances, and related service signals.

## 14. Common mistakes

| Symptom | Cause to check | How to handle |
|---|---|---|
| Readiness not accepting yet inside ApplicationReadyEvent | Availability event arrives after the ready event | Listen to the right event or check state after the callback |
| Just published refusing but app quickly returns to accepting | Another publisher or default lifecycle overwrote it | Identify readiness owner and update order |
| Readiness is refusing yet direct requests still arrive | No routing consumer or propagation lag | Check probes, routers, and client call paths |
| Database outage restarts many pods | Shared dependency included in liveness decision | Re-evaluate fault semantics and recovery policy |
| Listener slows down startup | I/O or long work on the event thread | Keep callbacks light and place tasks in proper lifecycle |
| Duplicate event logs | Repeated state publication or overlapping listeners | Separate publication from transition; check registrations |
| One listener receives events from multiple contexts | App has parent-child contexts | Scope appropriately and check event source/context |
| Missing final shutdown event | Forced kill or logging system already closed | Cross-check process status and external telemetry |
| Readiness API accepting but health group not UP | Group has other indicators or custom mapping | Check group members and health configuration |
| Incrementing event counter and calling it incident count | Includes normal startup/shutdown and repeated events | Define transitions, phases, and impact level |

In an application with multiple contexts, Spring can propagate events from a child context to ancestor contexts. Understand listener scope when interpreting repeated messages of the same type; do not assume every message is an independent application-wide change.

## 15. Hands-on exercise

In a test environment with Actuator:

1. Add a lightweight listener to log liveness and readiness.
2. Enable probe groups and start the application.
3. Correlate logs of `ApplicationStartedEvent`, runners, `ApplicationReadyEvent`, and availability events if listeners exist for those milestones.
4. Add a test runner with finite initialization work; observe readiness before and after completion.
5. Once ready, use a controlled internal call to publish `REFUSING_TRAFFIC`.
6. Read current state via `ApplicationAvailability` and check the HTTP readiness probe.
7. Publish `ACCEPTING_TRAFFIC` again only when test conditions have recovered and shutdown is not underway.
8. Verify liveness remains valid while readiness temporarily refuses traffic.
9. Perform a graceful shutdown, correlating logs with probe reachability and in-flight requests.

You do not need to create a public endpoint that alters readiness for this exercise. Trigger it from a test component or managed test harness in a dedicated environment.

Clearly note the difference between event publication time, internal API read time, and when the router actually redirects traffic. If testing without a router, state clearly that conclusions cover only internal state and probes.

## 16. Completion criteria

After the lesson, you should be able to:

- Distinguish liveness from readiness and choose the right meaning for each failure.
- Explain availability milestones during normal startup and shutdown.
- Track events without turning callbacks into long tasks or causing lifecycle failures.
- Read current snapshots via `ApplicationAvailability` and recognize history limits.
- Publish readiness deliberately, avoiding multiple publishers overwriting each other or re-accepting traffic while draining.
- Verify state through probes and understand external consumer latency.
- Separate normal lifecycle, telemetry loss, and service-impacting incidents.

`AvailabilityChangeEvent` lets an application publish decisions about operational health and traffic admission. Operational value emerges when those decisions have a clear owner, are logged at the right milestones, and are verified along the probe path to the orchestrator.