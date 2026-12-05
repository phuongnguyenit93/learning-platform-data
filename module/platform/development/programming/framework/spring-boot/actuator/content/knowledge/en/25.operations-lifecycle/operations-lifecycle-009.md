# Verifying readiness transitions and telemetry during shutdown

When a Spring Boot instance shuts down, at least four things can happen close together: readiness changes state, the web server stops accepting new requests, in-flight requests drain, and observability export paths start closing. If you only check `/actuator/health/readiness` once, you can miss state transitions or misinterpret a connection error.

A reliable check must combine in-app state, HTTP probe results, routing behavior, and client-side data. Spring Boot Actuator supplies useful observation points, yet endpoints share the server lifecycle. They are not an always-alive channel reporting that the process has exited.

This lesson uses Spring Boot 3.5 and a JAR application with an embedded web server as its baseline. Examples target development or staging environments that can be stopped and restarted. You do not need to open the shutdown endpoint to run these checks if the environment already has an orderly stop mechanism.

## 1. Distinguish four states often lumped together

| Layer | Question to answer | Observation source |
|---|---|---|
| Application availability | Does the app want to accept more traffic? | `ApplicationAvailability`, availability events. |
| HTTP health probe | Can the health group be read, and what is the response? | `/actuator/health/readiness` or additional paths. |
| Traffic orchestration | Does the proxy or platform still pick the instance for new requests? | Discovery, EndpointSlice, ingress, load balancer. |
| Actual work | Do accepted requests finish and is data processed properly? | Client, logs, traces, and business systems. |

`ReadinessState` has two main values: `ACCEPTING_TRAFFIC` and `REFUSING_TRAFFIC`. The second expresses that the app does not want traffic; the platform must respond through its routing mechanism. [Spring Boot: ReadinessState](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ReadinessState.html).

An enum by itself does not drain connections at a load balancer. Likewise, a failed probe response does not prove every in-flight request was aborted.

## 2. Expected behavior along the shutdown lifecycle

General model:

```text
Serving
  readiness: ACCEPTING_TRAFFIC
  server: accepts requests per normal configuration
          |
          v
Begin lifecycle shutdown
          |
          v
Graceful shutdown
  readiness: REFUSING_TRAFFIC
  server: rejects new requests per server mechanism
  accepted requests: given opportunity to complete within budget
          |
          v
Close completed
  context/server no longer serving
  no direct HTTP probes from that process
```

Spring Boot documentation describes readiness as `REFUSING_TRAFFIC` during graceful shutdown while noting HTTP probes may also stop accepting traffic. Therefore, availability state during shutdown is not always readable externally over HTTP. [Spring Boot: Probe Lifecycle](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.lifecycle).

You may observe valid sequences such as:

```text
HTTP 200 -> HTTP 503 -> connection error
```

or:

```text
HTTP 200 -> connection error
```

The second sequence is insufficient to conclude readiness failed to transition. The connector may have closed before the next probe. Correlate with other evidence in the application and platform.

The stop request timestamp, availability change timestamp, probe read timestamp, and routing update timestamp are not a single timestamp. Do not demand everything change within the same millisecond.

## 3. Preparing endpoints and check paths

An illustrative configuration:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

With default path settings, check two locations:

| Path | What it helps observe |
|---|---|
| `http://instance:9090/actuator/health/readiness` | Readiness via management server. |
| `http://instance:8080/readyz` | Readiness group via main server port. |

Spring Boot allows enabling probes outside Kubernetes and adding `/readyz` and `/livez` on the main port. This is helpful because a separate management context does not share the exact web infrastructure of the application port. [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Adjust these paths if base paths or custom paths are configured. Network and security policies must permit check sources within the right scope; you do not need to expose all management endpoints publicly.

Verification also needs a business request passing through the real user path, such as ingress or service. Polling the instance probe directly does not confirm every external proxy updated routing.

## 4. Recording availability from inside the application

You can use a lightweight listener to create extra milestones:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ReadinessLifecycleLog {

    private static final Logger log =
            LoggerFactory.getLogger(ReadinessLifecycleLog.class);

    @EventListener
    public void onReadinessChange(
            AvailabilityChangeEvent<ReadinessState> event) {
        log.info("readiness_changed state={}", event.getState());
    }
}
```

Spring Boot supports reading state with `ApplicationAvailability` and listening for changes with `AvailabilityChangeEvent`. Listeners confirm the event was published inside the process, complementing external probes. [Spring Boot: Managing Availability](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-availability.managing).

Keep listeners fast. Do not call an external API or perform long waits just to record a shutdown event. Event listeners and logging also have lifecycles; do not introduce a new network dependency that prolongs shutdown.

Logs should include instance, deployment version, and timestamp per infrastructure conventions. If multiple application contexts exist, understand the event source and avoid interpreting duplicate events as multiple independent shutdowns.

A log line proves the event was processed up to that log statement. It does not prove the load balancer withdrew the instance, the final request finished, or the log was durably shipped to central storage.

## 5. Separating readiness tests from context-closing tests

A useful experiment is changing readiness while the server keeps running, isolating the probe path and routing reaction. You might have an internal component like:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public final class ReadinessControl {

    private final ApplicationContext applicationContext;

    public ReadinessControl(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void refuseNewTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.REFUSING_TRAFFIC);
    }
}
```

This is an illustrative helper, not an invitation to create a public management endpoint. If an invocation path exists in a test environment, it must be managed and explicitly authorized. Updating availability via events is documented in `ApplicationAvailability`. [Spring Boot: ApplicationAvailability](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ApplicationAvailability.html).

The action above does not call `close()` and does not close the web server. You can test:

- Does the probe transition to unready?
- How long does the platform take to react?
- Does traffic through the service still reach the instance?
- Are direct requests to the instance still processed?

That last point is vital: refusing traffic at the availability layer is a contract with the routing system. It does not automatically act as a filter blocking every direct request inside the application.

When ending the test, restore readiness only if the instance is genuinely fit to serve and has not entered context closing. Do not schedule an automatic task to re-publish `ACCEPTING_TRAFFIC` after a fixed delay while shutdown has already started.

## 6. Reading probe results without conflating errors

In standard health mapping configuration, unready readiness may be represented by a non-serving health status, such as `OUT_OF_SERVICE`, with HTTP 503. If health groups or HTTP status mappings are customized, use the actual contract.

Classifying observations:

| Result | What can be concluded | What cannot yet be concluded |
|---|---|---|
| HTTP 200, status UP | Probe was called successfully and group reports healthy at that instant. | Every business API succeeds. |
| HTTP 503 with unready health | Endpoint returned unready per mapping. | Instance was removed from all traffic paths. |
| Connection refused or reset | Connection path not serving as expected at check time. | Whether readiness event was published or not. |
| Timeout | No result received within check deadline. | That shutdown is the only possible cause. |
| HTTP 401 or 403 | Issue or policy at access-control layer. | App is unready in a business sense. |
| HTTP 404 | Path or endpoint missing/disabled per config. | Probe accurately reflected readiness lifecycle. |

Do not substitute root `/actuator/health` for readiness without checking group members. Root health may include database, disk, or other indicators; the readiness group has its own scope. Conversely, a readiness group with custom checks may be unhealthy even while the readiness enum is accepting.

In check logs, keep timestamp, instance address, path, HTTP status, response time, and connection error type. Writing only “probe failed” leaves insufficient evidence to distinguish authorization failure from a stopped server.

## 7. Observing traffic along two distinct paths

Run two parallel check streams:

```text
Stream A: probe directly against the exact instance
          -> reveals instance state and reachability

Stream B: business requests through ingress/service/load balancer
          -> reveals experience through real routing paths
```

Calling only a multi-replica service may route probes to another healthy instance. Calling only the stopping pod directly misses how the routing layer reacts.

Identify which instance handled each request using mechanisms appropriate for test environments: logs with correlation IDs, traces, or managed response metadata. Do not add a new per-request metric label just for this.

Clients or proxies may retry automatically. A request that ultimately succeeds may have hit an error on the stopping replica and been retried on another replica. Record attempt counts or control retries during verification so you do not hide the behavior under observation.

Also separate requests accepted before drain from new requests. An existing keep-alive connection does not mean new requests sent over that connection belong to work accepted prior to shutdown.

## 8. Coordinating with platform state

In Kubernetes, EndpointSlice conditions such as `ready`, `serving`, and `terminating` help observe endpoints of a stopping pod. These conditions are not the same object as the `ReadinessState` enum inside the JVM. [Kubernetes: Endpoint Termination Flow](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/).

An investigation can place side by side:

```text
Availability event in JVM
HTTP readiness probe
Pod Ready / terminating state
Service EndpointSlice
Ingress / load balancer logs
Client outcomes
```

Do not require every layer to change state instantaneously and simultaneously. Platforms have probe intervals, failure thresholds, discovery updates, and multiple proxy layers.

Routing assumptions also have configuration-specific exceptions. For instance, a service might publish not-ready addresses intentionally, or clients might bypass normal routing. When new requests keep arriving, inspect real paths and configuration instead of merely lengthening a sleep.

Platform termination deadlines must cover real orchestration and cleanup steps. When the deadline expires, the process can be force-killed, losing both unfinished work and unexported observability data. [Kubernetes: Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

## 9. What limitations do metrics have near the end?

### Uncollected counters and timers

A request may complete after the final scrape, incrementing timer count and total time inside the JVM. If the endpoint stops serving before the next scrape, the backend may never see that increment.

Illustrative timeline:

```text
t = 0 s   Prometheus scrape succeeds
t = 2 s   Shutdown begins
t = 7 s   Final request finishes, meter is updated
t = 8 s   Server no longer serves metrics
t = 15 s  Next scrape fails or target is gone
```

From metrics data alone, do not conclude no request completed at second 7 simply because the stored backend count did not rise.

### Last gauge does not equal final state

An active-requests gauge at the last sample might equal 3. Afterward all three requests finish, yet no successful scrape remains. The backend retains the historical sample 3 without proof that the final JVM value was 3.

Conversely, a disappearing series is not a sample equal to 0. In Prometheus, a series may be marked stale when no longer returned and drop out of current queries per staleness rules. [Prometheus: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness).

### Up and target discovery

`up=0` reflects a failed scrape of a target still being scraped. Once a target is removed from discovery, do not assume a current `up=0` series persists forever to count stopped instances.

A rate or percentile line still showing minutes after shutdown can also come from the query lookback window. It does not prove the instance is still accepting new requests.

### Push registries

For push exporters, the lifecycle may perform a final close or send, but this must be verified against the registry and pipeline in use. Do not assume every exporter flushes durably or every batch reaches the backend before process exit.

Increasing external wait time may give more opportunity to export, yet does not replace managing queues, send errors, or exporter deadlines. Never make readiness healthy again just to keep the metrics endpoint alive longer.

## 10. Combining logs, traces, and client data

Metrics suit trends and distributions, yet end-of-lifecycle analysis often needs other evidence:

| Source | Investigative value | Limits to remember |
|---|---|---|
| Availability logs | Shows event was recorded in JVM. | Logs may still sit in buffers or collection pipelines. |
| Server lifecycle logs | Shows drain start, completion, or expiration. | Does not prove business outcome of every request. |
| Correlated request logs | Links request start, finish, and instance. | Avoid sensitive data and ensure sufficient log scope. |
| Traces | Breaks down operations and dependencies. | Sampling or exporter shutdown can drop final spans. |
| Client or proxy | Shows response/error observed by caller. | Retries can mask errors on earlier attempts. |
| Platform | Shows signals, pod status, and exit outcome. | Does not know whether transactions committed or rolled back. |
| Business systems | Confirms final processing state. | Requires suitable identifiers and business contracts. |

A good summary statement is: “Request A started before drain, server logs recorded completion, client received 200, while final metrics lacked the increment because no scrape occurred afterward.” These sources can agree even when snapshot counts do not match strictly.

If a client sees a reset yet the transaction committed, do not use readiness or HTTP counts to infer the business operation should be repeated. You need status checks and use-case idempotency.

## 11. Recommended verification matrix

| Scenario | What to observe |
|---|---|
| Change readiness while server runs | Events, health group, routing response; direct requests may still succeed. |
| Soft stop with no requests | State transitions and close time; does not wait full timeout with no work. |
| Soft stop with request shorter than budget | Accepted request finishes; where new requests go. |
| Stop with request exceeding budget | Timeout behavior, work state, and client outcome. |
| Separate management port | Compare management probe, main-port probe, and business path. |
| Scrape interval longer than drain | Potential missing final update; do not equate missing series with 0. |
| Slow exporter or collector | Whether final data queues, drops, or hits deadline. |
| Platform forced stop | Cleanup limits and evidence of incomplete work. |

Tests need bounded load and deadlines in a suitable environment. You do not need to run every scenario in production to understand core behavior.

Across runs, keep the same version, configuration, and instance identity. Changing probe interval, timeout, server, and client retries simultaneously makes results hard to compare.

## 12. A concrete hands-on sequence

1. Prepare a test route with known duration, such as a few seconds, and a steady stream of normal requests over the routing path.
2. Confirm initial readiness is accepting, probes are reachable, and clients record the handling instance.
3. Begin collecting availability logs, lifecycle logs, routing info, probe results, and client requests.
4. Launch a moderately long request so in-flight work exists during shutdown.
5. Send a soft stop request to the exact instance via the environment mechanism.
6. Monitor probes until connections cease; preserve error types instead of turning all errors into an unexplained 0.
7. Track accepted requests, new requests, and client/proxy retry attempts.
8. Correlate the last metric sample with the last request timestamp, explicitly noting the uncollected window.
9. Confirm the process exited and whether the platform restarted or replaced the replica per policy.
10. Analyze along the timeline, separating direct observations from inferences.

Do not declare a universal “standard propagation delay” from a single test for all environments. Measure multiple times under representative infrastructure configs, then set criteria fitting the system's rollout contract.

## 13. Evaluation criteria

A check meets its goal when sufficient evidence supports committed claims, such as:

- Availability enters the proper state during shutdown per chosen lifecycle.
- Probes and access rights work properly prior to stop; subsequent errors are categorized.
- Platform stops sending new traffic per evaluated mechanism and reaction window.
- Requests accepted before drain are handled within budget and application contract.
- Background work has dedicated stop mechanisms rather than being assumed safe via HTTP drain alone.
- Close duration fits within external deadlines with reasonable headroom.
- Limits of final logs, metrics, and traces are documented rather than fabricated as zero values.

Not every test must observe HTTP 503 if the connector stops serving too fast for probes to catch the state. In that case, event evidence and traffic behavior are needed to draw measured conclusions.

Conversely, seeing 503 is insufficient if the load balancer continues sending new requests or the platform kills in-flight requests before the committed deadline.

## 14. Check your understanding

**Probe jumps straight from 200 to connection refused. Is it certain the app never published REFUSING_TRAFFIC?**

No. Readiness may have transitioned while the connector closed before the next read. Check events, logs, and routing data.

**Does switching readiness to refusing automatically stop the server?**

No. Availability state and context closing are separate mechanisms. Readiness guides platform routing; direct requests must still be tested along the real path.

**If management health still returns UP, is the business port definitely accepting connections fine?**

No. The management context has its own infrastructure. Probe via the main port and business requests to verify what serves users.

**Last active-requests gauge was 2, then the series vanished. Can you conclude two requests were lost?**

Not yet. They may have finished after the last scrape. Use logs, traces, clients, and business state to confirm.

**If rate stays non-zero for a few minutes after shutdown, does the instance still receive traffic?**

Not necessarily. The query may be evaluating historical data in its range window. Check sample timestamps and sources.

**Does missing final trace data contradict a client log showing a received response?**

No. Sampling and export shutdown can drop traces. Each source is evidence for one part of the pipeline and must be cross-checked within its scope.

When verifying a stopping application, keep readiness state, probe reachability, routing behavior, and work outcomes distinct. Observability data is valuable only when you know where it was recorded, when it was recorded, and what portion may have been lost before the process exited.