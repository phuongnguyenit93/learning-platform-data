# Coordinating traffic drain, in-flight completion, and shutdown timeouts

When replacing versions or scaling down instances, an application must leave the serving path without abruptly severing work in an uncontrolled way. Merely enabling graceful shutdown or raising a timeout is not enough: infrastructure must stop sending new work, the application must wait for permitted work to finish, and the whole process must fit within the process termination budget.

Spring Boot Actuator provides readiness signals to observe traffic admission capability. Spring Boot provides graceful shutdown for supported web servers. These mechanisms must be coordinated with load balancers, container runtimes, and resource lifecycles inside the application.

This lesson focuses on a continuously running HTTP service. Background jobs, message consumers, and long-lived connections are considered separately because they do not automatically share the same completion boundary as an HTTP request.

## 1. Three things to coordinate

| Task | Goal | Related mechanism |
|---|---|---|
| Stop dispatching new work | Avoid growing the workload to drain | Readiness, discovery, load balancer, admission policy |
| Complete in-flight work | Reduce cut-off requests and half-done tasks | Graceful shutdown, worker and resource lifecycles |
| Bound wait time | Process exits within budget | Application, container, and platform timeouts |

A coordination model:

```mermaid
flowchart LR
    A[Request to withdraw instance] --> B[Mark as refusing traffic]
    B --> C[Infrastructure updates routing paths]
    C --> D[Drain accepted work]
    D --> E[Close resources and exit]
    D --> F[Budget exhausted: terminate per policy]
```

The diagram shows coordination intent. In real deployments, routing updates and server closing can happen concurrently rather than as a strictly synchronized sequence with instant acknowledgment at each step.

Two questions must be kept separate:

- “Does the router still pick this instance for new requests?”
- “Does the instance still admit new requests for processing?”

A readiness probe does not replace the web server's mechanism for closing request admission. Conversely, closing the server does not prove every proxy has removed the instance from its target list.

## 2. Enable graceful shutdown explicitly

Configuration example:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Explicit configuration clarifies intent across environments and versions. Do not rely on assuming all Spring Boot versions share identical defaults.

Graceful shutdown occurs when the application context closes: the web server stops allowing new requests per its server mechanism and grants a wait window for in-flight requests. `timeout-per-shutdown-phase` adjusts the wait duration per shutdown phase. [Spring Boot graceful shutdown guide](https://docs.spring.io/spring-boot/3.3/reference/web/graceful-shutdown.html)

If no requests are in progress, the application does not have to wait a full `30 s`. That is a phase wait limit, not a fixed delay before stopping.

Behavior for new requests depends on the web server, protocol, and persistent connections. Clients may see refused/closed connections or unavailable responses; do not promise every server returns HTTP `503` identically. [Request rejection behavior during shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html)

## 3. Distinguish readiness from stopping connection acceptance

You can enable health probe groups to observe state:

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
GET /actuator/health/readiness
GET /actuator/health/liveness
```

Readiness helps infrastructure decide whether to send traffic to an instance. In an intentional instance-drain procedure, the refusing-traffic state must be consumed by the routing layer.

If the application publishes `ReadinessState.REFUSING_TRAFFIC`, that is an internal signal surfaced through the corresponding probe. It does not automatically install a filter rejecting every request to the instance address, nor does it cancel running requests.

There are latencies to measure:

```text
Publish state or initiate termination
  → probe/discovery updates
  → router receives new configuration
  → new traffic to instance drops
```

A client calling the instance IP directly can bypass readiness completely. Keep-alive connections or proxy connection pools must also be verified over real network paths.

If a route-drain window is needed before closing the server, design an explicit drain mechanism. Do not assume adding an arbitrary sleep alone proves every router finished updating.

## 4. Which requests are waited on to finish?

For a typical synchronous request, the flow is:

```text
Accept request
  → run business logic and downstream calls
  → complete response
```

If the server accepted the request before graceful shutdown began, it is given a chance to complete within server-supported limits. This is “having time to finish,” not a guarantee that every request always succeeds.

Causes that can still produce errors:

- Request takes longer than remaining wait time.
- Downstream hangs or has mismatched timeouts.
- Proxy/client times out before the application does.
- Process is force-killed by the platform.
- Needed resources are closed prematurely by another component.

The needed drain time is the **remaining work** of requests running at that moment—not necessarily the full initial duration of the longest request.

With concurrent requests, do not sum all durations into a linear shutdown time. However, resource contention during drain can lengthen actual completion time; measure under representative concurrency.

## 5. Timeouts exist in multiple layers

| Layer | Example | Expiration can lead to |
|---|---|---|
| Downstream call | HTTP client timeout, query timeout | Aborting the pending call per its mechanism |
| Request | Business deadline or async timeout | Request returning error or cancelling per implementation |
| Proxy/client | Gateway timeout, client timeout | Client stops waiting even if server keeps running |
| Shutdown phase | `timeout-per-shutdown-phase` | Lifecycle proceeds with closing after wait limit |
| Container/platform | Grace period before force kill | Still-running process may be forcibly terminated |

Raising the shutdown timeout does not automatically raise gateway or downstream timeouts. A client that already gave up may never receive a successful response even if the server finished writing data before exit.

Set appropriate deadlines for internal operations so requests do not wait forever. For a request with multiple sequential steps and retries, budget the entire chain rather than giving every call the same large timeout.

Do not use shutdown timeouts as a latency-control mechanism for day-to-day requests. Those are two distinct goals.

## 6. timeout-per-shutdown-phase is not a whole-process timeout

Spring can stop multiple `SmartLifecycle` groups by phase. Higher-phase components usually stop before lower-phase ones; asynchronously stopping components must invoke their completion callback on time. [SmartLifecycle API](https://docs.spring.io/spring-framework/docs/6.2.9/javadoc-api/org/springframework/context/SmartLifecycle.html)

Thus a `30 s` setting does not mean time from receiving a stop signal to JVM exit is always under `30 s`. Beyond the web server phase, there may be other phases, cleanup, and resources to close.

Measure:

```text
Application shutdown time
= actual duration of relevant steps/phases
  + cleanup and remaining teardown
```

This is a budget model, not a formula claiming every phase uses its full timeout or every task runs sequentially. To estimate a conservative bound, inspect the sequential phases that actually exist in the application and verify by observation.

When implementing lifecycle for custom workers:

- Stop accepting new work before reporting stopped.
- Only invoke the callback after permitted work has finished or been validly handed off.
- Do not forget the callback, causing lifecycle to wait until expiration.
- Do not report completion early while tasks still use resources about to be closed.

Avoid picking an arbitrary phase without checking phases of related components in the version in use.

## 7. Designing the platform termination budget

If the platform has a finite grace period, construct a budget:

```text
T_hook + T_application_shutdown + T_margin < T_platform_grace
```

Where:

- `T_hook`: hook duration before sending the stop signal, if any.
- `T_application_shutdown`: actual application close time that must be permitted.
- `T_margin`: headroom for orchestration lag and variance.
- `T_platform_grace`: external limit before forced termination.

Hypothetical example:

| Item | Illustrative budget |
|---|---:|
| Hook for route drain | 10 s |
| Measured HTTP drain and app close parts | 40 s |
| Headroom | 15 s |
| Platform grace | 75 s |

`10 + 40 + 15 = 65 s`, leaving room below `75 s`. These numbers illustrate the reasoning, not default settings to copy.

If the application has legitimate requests lasting several minutes, address that requirement in the business model: justify a larger budget, break up work, or move to durable jobs. An arbitrarily huge timeout can drag out rollouts and recovery while still failing to guarantee completion on machine failure.

## 8. Coordinating in Kubernetes

When Pod termination begins, kubelet and the control plane perform tasks related to stopping containers and updating endpoints. Do not picture this as a synchronous transaction guaranteeing every proxy received the update before the process starts closing. [Pod termination lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)

Illustrative Pod spec snippet:

```yaml
spec:
  terminationGracePeriodSeconds: 75
  containers:
    - name: checkout
      image: checkout-service:example
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: 8080
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 1
```

This is an excerpt, not a complete manifest. Image, ports, probe authentication, and health paths must match the real deployment.

If adding `preStop`, the hook's duration sits inside the grace period. The hook completes before the regular TERM signal is sent to the container; it does not receive a separate budget outside `terminationGracePeriodSeconds`. [Container lifecycle hooks rules](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)

Optional example in a test image having `/bin/sh` and `sleep`:

```yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 10"]
```

This pause can be part of a strategy giving routing updates time to propagate. It does not change availability in Spring Boot, does not verify routers drained, and does not prove every request is preserved. Minimal images may also lack those executables.

Do not set the hook close to the entire grace period and expect the application to have enough time left for SIGTERM. Increasing `terminationGracePeriodSeconds` should accompany shutdown measurements and rollout goals, not merely mask a hung hook.

## 9. Stop signals must reach the JVM

Graceful shutdown requires the process to have an opportunity to run shutdown. Check:

- Does the runtime send the right stop signal to the application process?
- Does the entrypoint or wrapper forward signals properly?
- Is the container stop timeout sufficient for the application budget?
- Does the local run tool actually request an orderly stop?

An exec-form container entrypoint avoids shell wrappers trapping signals, for example:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/checkout-service.jar"]
```

If using a script to prepare and launch the JVM, design the script to exec or forward signals properly. Seeing a container stopped does not prove the application's shutdown hook ran.

In a Docker test environment, you can stop the container with an appropriate wait time, substituting your actual lab container name:

```text
docker stop --time 75 checkout-shutdown-lab
```

Do not use force kill as a regular test of graceful shutdown. Force kill is a separate scenario for testing data durability and recovery.

## 10. Background work does not automatically finish with HTTP drain

An endpoint returning `202 Accepted` after handing work to an executor has already finished the HTTP portion. Remaining background work is not necessarily in the list of requests the web server is draining.

Separate policies are needed for:

| Work type | Shutdown questions |
|---|---|
| Task executor | Does it stop accepting new tasks, wait on queue, and bound wait time? |
| Scheduler | Can it trigger new work while draining? |
| Message consumer | Does it stop pulling new messages, and how does it process/ack or requeue? |
| Producer/exporter | Does it have bounded flush, and what data could be lost? |
| SSE/WebSocket/long streams | Are there close signals, reconnect, and resume points? |

Inspect the configuration of the actual bean in use. An auto-configuration property for an executor does not necessarily govern an executor created manually with `new` or by another library.

Do not wait indefinitely for every task. Long, important work should have checkpointing, durable queues, or state persistence so another instance can resume by design.

For message consumers, commit order relative to ack affects message loss or duplicate processing. HTTP graceful shutdown provides no delivery guarantees for message streams.

## 11. Keep required resources alive until work finishes

An in-flight request may still need a connection pool, HTTP client, cache, or executor. If a listener closes them prematurely, requests can fail even while the web server still has wait budget left.

Coordination principle:

```text
Stop work-intake sources
  → complete/hand off accepted work
  → close resources used by that work
```

Use managed lifecycles and proper dependency ordering rather than manually closing datasources or shared clients upon seeing a “shutting down” event.

`@PreDestroy` suits bean-lifecycle cleanup, not full drain design. A very long callback or unbounded network operation can still drag out shutdown.

For business data changes, “client did not receive response” does not mean the transaction definitely did not commit. For safe retries, consider idempotency keys, data constraints, and duplicate-handling mechanisms. Graceful shutdown lowers the probability of mid-flight interruption; it does not replace correctness when a process can die at any instant.

## 12. Creating a slow endpoint specifically for the lab

The following example uses Spring MVC and activates only under profile `shutdown-lab`:

```java
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@Profile("shutdown-lab")
@RestController
public class ShutdownLabController {
    private static final Logger log =
            LoggerFactory.getLogger(ShutdownLabController.class);

    @GetMapping("/lab/slow")
    public Map<String, Object> slow(
            @RequestParam(defaultValue = "10") int seconds) {
        if (seconds < 1 || seconds > 45) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "seconds must be between 1 and 45");
        }

        String requestId = UUID.randomUUID().toString();
        log.info("lab request started id={} seconds={}", requestId, seconds);
        try {
            Thread.sleep(seconds * 1000L);
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            log.info("lab request interrupted id={}", requestId);
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE, "lab request interrupted", ex);
        }
        log.info("lab request completed id={}", requestId);
        return Map.of("requestId", requestId, "seconds", seconds);
    }
}
```

This is a lab tool blocking a servlet thread to simulate a slow request, not a production pattern for slow processing. With WebFlux, do not copy `Thread.sleep` onto the event loop; use an appropriate asynchronous simulation.

The request ID in the example correlates logs; do not put it into metric tags. Nor does the endpoint simulate transactions or background tasks; test each of those separately.

## 13. Testing completion and expiration in two separate runs

### 13.1. Request within budget

1. Run the lab application with graceful shutdown and `30 s` phase timeout.
2. From another terminal, call:

```text
curl.exe --max-time 60 "http://localhost:8080/lab/slow?seconds=10"
```

3. Once logs confirm the request started, request an orderly stop in the terminal or corresponding runtime.
4. Confirm the request accepted before shutdown had a chance to finish, the client received a response, and the process exited afterward.
5. Try sending new requests during drain and record actual server/client behavior.

Set client timeout high enough so the test does not fail simply because the client gave up before the observed event.

### 13.2. Request exceeding the wait window

In another clean run, call a `45 s` request, wait for the start log, then stop while remaining time exceeds the `30 s` phase timeout.

The goal is verifying the wait limit takes effect, observing logs, and seeing how clients are affected. Do not require every server to return the exact same status code or interrupt requests identically upon expiration.

Timing between request start and stop matters. If you wait nearly `45 s` before stopping, the request can still finish inside the `30 s` remaining and cease to be an over-budget test.

## 14. Testing on the real routing path

Testing a single instance directly proves only part of the behavior. With a cluster behind a proxy/load balancer:

1. Run at least two instances under suitable lab conditions.
2. Generate traffic where the serving instance is identifiable via logs or managed metadata.
3. Drain one instance using the real deployment procedure.
4. Measure the time until the last new request enters that instance.
5. Correlate started requests, completed requests, client errors, and process exit timestamp.
6. Test persistent connections and important system request types.
7. Verify remaining capacity can carry the load while one instance drains.

Do not count only `5xx` responses. Connection resets, timeouts, and client connection errors also reflect shutdown impact.

SSE or WebSockets can live indefinitely compared to normal requests. Design close signals, reconnect, and resume offsets if business logic requires; do not solve this by raising grace periods indefinitely.

## 15. Signals to observe and evaluation criteria

Cross-check:

- Timestamps of termination request, readiness change, and server close start.
- Active request count, new request rate, and remaining duration.
- Completion or failure logs of identified lab requests.
- Close duration of each component/phase and JVM exit time.
- Client errors, proxy errors, and container exit status.
- Status of unfinished tasks/messages and subsequent recovery outcomes.

Metrics may miss scraping once the server closes or before the process exits. Combine data from clients, proxies, and logs; do not treat the absence of a final metric point as proof of a clean drain.

A forced exit code must be correlated with runtime events. Do not infer a single cause from one number while ignoring expired grace, out-of-memory, or other operational actions.

## 16. Common mistakes

| Symptom | Possible cause | How to handle |
|---|---|---|
| Readiness refuses yet requests still arrive | Slow routing update, direct client calls, or old connections | Measure real network path and drain mechanism |
| Short requests fail during shutdown | Dependency closed early or proxy has short deadline | Check resource lifecycles and multi-layer timeouts |
| No graceful shutdown logs | JVM did not receive signal properly or was force-killed | Check entrypoint, runtime, and stop budget |
| Raised phase timeout yet still killed early | External grace shorter than total workflow | Re-budget hooks, app shutdown, and headroom |
| Pod uses nearly all grace before SIGTERM | preStop consumes the time | Shorten/redesign hook or justify higher budget |
| HTTP drain succeeded yet tasks were lost | Background tasks decoupled from HTTP lifecycle | Manage executor/job and state persistence separately |
| Shutdown waits until timeout every time | A lifecycle callback fails to report completion | Check callbacks, queues, and running tasks |
| Retries create duplicate operations | Response severed after business commit | Design idempotency and outcome state checks |
| Local test passes yet rollout fails | Did not test proxy, keep-alive, and remaining load | Test under real deployment topology |

## 17. Hands-on exercise

Design a shutdown workflow for an application with HTTP requests and a background worker:

1. Document when new work intake stops at each source.
2. Configure graceful shutdown and write down timeout budgets per layer.
3. Measure a short request, a request exceeding the budget, and a task decoupled from the HTTP response.
4. Test stopping with an orderly signal and compare against a forced kill in the lab.
5. If using Kubernetes, include `preStop` inside termination grace and verify with actual timestamps.
6. Verify retries do not duplicate business operations outside policy.
7. List which types of work need checkpointing/handoff instead of waiting until completion.

The recorded result should include timeline, client responses, exit time, and work outcomes. A single line `server.shutdown: graceful` is not enough to prove the workflow meets requirements.

## 18. Completion criteria

The workflow meets its goal when:

- There is a verified mechanism to stop routing or accepting new work.
- In-flight requests have completion time aligned with valid deadlines.
- Background work and long-lived connections have dedicated lifecycle policies.
- Resources do not close before work that still depends on them.
- Total hook, drain, cleanup, and headroom fit within platform grace.
- Behavior on expiration or sudden termination is understood and recoverable.
- Evidence comes from application, clients, and routing infrastructure together.

Orderly shutdown is coordination among work dispatchers, work processors, and process-lifetime controllers. When all three parties share a consistent budget and are tested together, rollouts reduce disruption while exiting in bounded time.