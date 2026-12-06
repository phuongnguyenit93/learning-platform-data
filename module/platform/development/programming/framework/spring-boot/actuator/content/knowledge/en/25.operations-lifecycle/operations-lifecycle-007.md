# Calling shutdown vs. configuring graceful web-server shutdown

Calling `POST /actuator/shutdown` and setting `server.shutdown=graceful` address two different parts of stopping a Spring Boot application. The endpoint is one way to ask the application to close its application context. The graceful shutdown setting defines how the embedded web server handles requests while the context is closing.

Enabling the endpoint alone does not guarantee in-flight requests will finish. Configuring graceful shutdown alone does not stop the application until some trigger requests shutdown. Understanding this difference helps you design rollouts, manage readiness, and diagnose cut-off requests during replica replacement.

This lesson uses JAR-packaged applications with an embedded web server and Spring Boot 3.5 as its baseline. Check your version, server type, and runtime environment before applying these notes to a WAR in an external container or a different Spring Boot release line.

## 1. Three layers that must align when stopping an application

```text
Shutdown trigger
  - shutdown endpoint
  - appropriate process stop signal
  - lifecycle code closing the context
           |
           v
Spring application context begins closing
           |
           v
Per-component shutdown policy
  - web server stops admitting new requests and waits for in-flight requests
  - consumers or executors stop per their own mechanism
  - beans and resources are closed
           |
           v
Process exits within the platform budget
```

Three questions must be answered separately:

1. **Who initiates shutdown?** An administrative command, the deployment platform, or application code?
2. **How does the application shut down?** Is there a drain phase, a wait limit, and background work management?
3. **How long does the outside wait?** When will the runtime, service manager, or orchestrator force-kill?

A proper setting in the middle layer cannot save an external workflow that terminates the process too early. Conversely, giving a process one minute before kill does not teach the web server how to drain if internal policy is misconfigured.

## 2. The shutdown endpoint is a shutdown trigger

Actuator provides the `shutdown` endpoint, invoked via POST. Its purpose is to request stopping the application, not merely changing a health status or temporarily taking an instance out of a load balancer. [Spring Boot Actuator: Shutdown API](https://docs.spring.io/spring-boot/api/rest/actuator/shutdown.html).

```http
POST /actuator/shutdown
```

A response may contain a message:

```json
{
  "message": "Shutting down, bye..."
}
```

This response does not prove that by the time the client reads it, every request, thread, and resource has finished closing. Shutdown proceeds according to the application lifecycle. Nor should a client disconnect be used as proof that the stop request was definitely never executed.

The endpoint affects only the application receiving the call. It does not delete a Deployment, reduce desired replica counts, or stop other instances of the service. If the platform has a restart policy, the stopped process may be started again.

### The endpoint is disabled by default

With Spring Boot 3.5, permitting the endpoint operation and exposing it over HTTP are two configuration layers. Example in a controlled management environment:

```yaml
management:
  endpoint:
    shutdown:
      access: unrestricted
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

`access: unrestricted` permits the operation at the Actuator layer; it does not mean any network user should be granted permission to call it. Spring Security, network policies, and admin permissions still need separate configuration. Spring Boot documentation also limits the shutdown endpoint to JAR packaging. [Spring Boot: Endpoint Access](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.controlling-access).

Older versions had a different enablement property model. Do not copy `management.endpoint.shutdown.enabled` from another guide and mix it with access properties without checking versions.

If there are global access limits or exclude rules, adding the endpoint to `include` may still be insufficient. 401/403 errors can also stem from authentication, authorization, or CSRF—not graceful shutdown policy.

## 3. Graceful shutdown is a web server policy

Illustrative configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

In Spring Boot 3.5, graceful shutdown is enabled by default for supported embedded servers. Declaring it explicitly in examples makes intent clear and avoids assuming defaults from another version. [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

When the context closes via a proper lifecycle path, the web server enters a controlled stop phase:

- Stops allowing new requests to be served per server mechanism.
- Gives requests already in progress a chance to complete within the wait window.
- After the wait limit, continues shutdown rather than waiting indefinitely for all work.

This does not guarantee any particular request will return success. Requests can still fail due to databases, client timeouts, application errors, or other constraints during drain.

To choose immediate stop at the web server layer, configure:

```yaml
server:
  shutdown: immediate
```

`immediate` does not mean deleting all Spring bean closing mechanisms. It changes the web server shutdown policy; application context lifecycle and resource-closing callbacks still apply.

## 4. How do the two independent settings combine?

| Shutdown endpoint | Web server policy | Meaning on stop |
|---|---|---|
| Not exposed or disallowed | Graceful | Cannot call endpoint over HTTP; can still shut down cleanly via another valid lifecycle trigger. |
| Allowed and exposed | Graceful | Calling the endpoint can start context close; web server applies configured drain. |
| Allowed and exposed | Immediate | Calling the endpoint still requests stopping the app; web server does not apply the graceful request wait window. |
| Not exposed or disallowed | Immediate | Another trigger is needed to stop; web server policy remains immediate. |

Two practical takeaways from this table:

- You do not need to open the shutdown endpoint just to benefit from graceful shutdown when deploying with properly handled stop signals.
- Do not use a successful endpoint call as a complete test of web server draining.

The application does not wait until zero traffic exists before starting to close just because an endpoint is named shutdown. If a route-removal phase is needed before closing, that must be designed as part of the operational procedure.

## 5. How does stopping by signal differ from calling the endpoint?

A service manager or orchestrator typically sends a stop signal to the process. With a stop path handled properly by the runtime and Spring, the shutdown hook can close the application context and then apply the same server graceful policy.

Check the actual signal delivery path:

- Does the Java process receive the signal?
- Does a shell wrapper trap the signal without forwarding it to Java?
- Does an IDE tool perform a soft stop or a forced termination?
- Has the shutdown hook or lifecycle mechanism been customized?
- Does the platform wait long enough before force-killing?

A forced termination signal gives the application no chance to run the full stop sequence. Thus, the same build can drain cleanly when running as a JAR under a service manager yet get cut off immediately when using another tool's stop button.

The endpoint adds an HTTP control path with its own authentication and permissions. It does not replace configuring signals, grace periods, or platform restart policies.

## 6. Illustrative timeline with an in-flight request

Suppose a request was already accepted by the server and needs eight more seconds to finish. Graceful shutdown has a 20-second wait budget:

```text
t = 0 s   Request A is running
          A trigger requests closing the context
                |
                v
          Web server begins graceful shutdown
          Stops letting new requests be served as during normal operation
                |
t = 8 s   Request A finishes if remaining conditions allow
                |
                v
          Shutdown proceeds
```

In this example, drain gives A an opportunity to complete. If A needed 35 seconds while the phase wait is only 20 seconds, do not assume Spring automatically extends the budget to 35 seconds.

Nor should 20 seconds be interpreted as a minimum sleep time before stopping. When no requests remain to wait for and completion conditions are met, the stop phase can finish sooner.

For new requests arriving after drain begins, client-visible symptoms depend on the server and network path. It might be connection refusal, a service-unavailable response, or persistent connection behavior. Do not establish a universal criterion that every server must return HTTP 503 for every new request.

Test long-lived connections like streaming, SSE, or WebSockets specifically against your server and framework. Do not infer their behavior from a short HTTP request example.

## 7. Readiness and removing the instance from traffic routing

Graceful shutdown focuses on stopping the server and requests inside the application. Load balancers, ingress, and service discovery sit outside the process with their own update schedules.

A workflow may need to coordinate:

```text
Stop selecting the instance for new requests at the routing layer
                    |
                    v
Allow routing changes to propagate per environment mechanism
                    |
                    v
Ask the application to close
                    |
                    v
Drain already-accepted requests
                    |
                    v
Terminate the process
```

This is a coordination model, not a claim that every platform executes steps strictly sequentially like the diagram. Some actions may happen concurrently, and existing connections may remain in routing paths.

Readiness announces ability to accept traffic per the application contract. It does not automatically cancel in-flight requests. Conversely, flipping readiness to refusing traffic does not automatically close the context or stop the process.

Distinguish clearly:

| Signal or action | What it says or does |
|---|---|
| Readiness unready | Instance should not be chosen for new traffic per platform mechanism. |
| Graceful web shutdown | Server is stopping new admission and waiting on in-flight work per policy. |
| Liveness unhealthy | Platform may consider restarting per policy; this is not a default drain switch. |
| POST shutdown | Asks the instance receiving the call to begin shutting down. |

Do not intentionally fail liveness just to drain traffic when the real goal is a drain workflow. That can trigger a restart path with unwanted deadlines and effects.

## 8. Per-phase timeout is not a whole-process deadline

The name `spring.lifecycle.timeout-per-shutdown-phase` is crucial: the setting governs wait time per lifecycle phase. It does not automatically put a hard cap on every callback, every phase, and total process lifetime.

For example, the application may need:

```text
Web server drain phase
+ other component shutdown phases
+ destroy callbacks or resource closing
+ additional process cleanup
```

If multiple phases must wait, total time can exceed one phase's value. A blocked custom close callback is also not guaranteed to be bounded the way an operator expects solely via this property.

In `SmartLifecycle`, the `stop(Runnable)` callback must be invoked once the component has actually stopped so the lifecycle processor knows it can proceed. Mishandling the callback can cause waiting until timeout or reporting early completion while work continues. [Spring Framework: SmartLifecycle](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html).

Therefore, define the whole-process deadline at the platform layer and budget internal portions with headroom. Do not set the exact same value at every layer and assume they start and finish at the same instant.

## 9. Coordinating with Kubernetes or similar runtimes

Kubernetes typically asks the runtime to stop a container with TERM per the active signal contract, then force-kills if the grace period expires. A `preStop` hook, if configured, shares the termination time budget with container stop; it is not added for free outside the budget. [Kubernetes: Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/), [Kubernetes: Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

An illustrative budget example:

```text
Total stop budget:                   60 seconds
Pre-TERM orchestration window:        5 seconds expected
Web drain wait window:               20 seconds
Remaining phases and cleanup:        must measure in practice
Safety margin:                       must remain sufficient
```

Do not treat this example as an optimal configuration for every service. If other phases add up significantly, 60 seconds may still be insufficient. If the system only has short requests and light cleanup, avoid keeping an unnecessarily long window.

A Pod spec snippet expresses only the total deadline:

```yaml
spec:
  terminationGracePeriodSeconds: 60
```

This field does not enable Spring Boot graceful shutdown and does not define how the web server handles requests. It must be coordinated with application configuration and signal delivery.

Do not add a `preStop` hook calling the shutdown endpoint if the platform already sends proper signals and the workflow does not need that HTTP path. If there is a reason to use a hook, ensure it targets the right instance, has credentials, has a timeout, and does not let pre-TERM waiting consume the budget.

Avoid calling through a load-balanced service when the goal is stopping the current pod: the call may land on another replica. Instance control paths must have clear identity.

## 10. Background work is not automatically protected by web drain

A request can submit a task to an executor and return HTTP 202. Once the response completes, remaining background work is no longer an HTTP request being drained by the web server.

Similarly, an application may have:

- Message consumers processing messages.
- Schedulers running jobs.
- Executors with queued and running tasks.
- Unflushed batches of data.
- In-use transactions or external resources.

These components need their own shutdown contracts: stop accepting new work, wait or hand off unfinished work, bound waiting time, and close dependencies in order. Use framework and library lifecycle mechanisms rather than an arbitrary sleep loop inside a close callback.

`@PreDestroy` is not a callback invoked per in-flight request. It is tied to bean lifecycle. Waiting too long or closing shared resources too early inside a callback can affect other components trying to finish.

Graceful shutdown also does not automatically create an exactly-once guarantee. A client that loses the response after a transaction committed may retry. Idempotency, ack mechanisms, and business state persistence still need design per use case.

## 11. Testing the stop workflow under controlled conditions

Run this in a development or staging environment that can be stopped and restarted. The goal is verifying behavior, not just checking a call returning JSON.

### Scenario A: without opening the shutdown endpoint

1. Configure web graceful and an explicit timeout.
2. Start a request with a known duration shorter than the wait window.
3. While the request runs, use the environment's soft stop mechanism.
4. Observe whether the request completes, how the server handles new requests, and when the process exits.

This scenario demonstrates signal delivery and web policy work without needing an HTTP shutdown endpoint.

### Scenario B: using an authorized shutdown endpoint

1. Enable and expose the endpoint only in a secured test environment.
2. Start a moderately long request on the application port.
3. Send POST to the exact instance over the designated management path.
4. Observe the command response, in-flight request, lifecycle logs, and process exit time.

If management runs on a separate port, do not assume results on the management port fully describe admission and drain on the application port. Test the actual user flow.

### Scenario C: exceeding the budget

Create a task longer than the wait window under controlled conditions. Observe how the system proceeds to shut down after timeout, what the client receives, and whether work state matches the contract.

Do not expect universally that every Java task is interrupted at the exact second of timeout. What needs checking is the actual behavior of the server, components, and external deadlines.

### Scenario D: forced stop path

Compare against an isolated scenario where the process gets no cleanup chance. Results establish the limits of graceful shutdown, though forced termination should not be used as a routine rollout step when drain is intended.

For each scenario, record stop start time, active request count, client responses, exit time, and platform-reported exit reason.

## 12. Signals to observe when requests break during deploy

| Data | Question to answer |
|---|---|
| Graceful start and finish logs | Did the stop phase execute, and did it time out? |
| Signal and process exit timestamps | How long was Java given to wait; any signs of forced kill? |
| Active requests and latency | What work was running at stop time? |
| Client, proxy, or ingress logs | Did error come from server, closed connection, or another layer's timeout? |
| Readiness state and routing | Was new traffic still sent to the stopping instance? |
| Executors or consumers | Did non-HTTP work stop according to contract? |
| Database or destination systems | Did transactions commit, roll back, or remain unknown? |

Metric scraping may also stop as the application closes. Missing a final sample does not prove active requests dropped to 0. Combine logs, client data, and platform events when investigating end-of-lifecycle behavior.

If shutdown drags on, a thread dump while the process is still alive can help find callbacks, locks, or I/O blocking shutdown. Collect via an authorized management path; do not assume endpoints stay available across every phase.

## 13. Common misinterpretations

| Hasty conclusion | Proper understanding |
|---|---|
| “POST shutdown returned success so all requests are done.” | Acknowledging the command does not prove the entire close process finished. |
| “With server.shutdown=graceful, requests are never lost.” | It is a bounded opportunity to finish; timeouts, errors, and external deadlines still exist. |
| “Graceful requires opening the shutdown endpoint.” | Another lifecycle trigger can initiate the same context closing flow. |
| “No need to configure signals since timeout is set.” | Without receiving a soft stop flow, internal policy may never run. |
| “20-second timeout means process always exits after 20 seconds.” | It is a per-phase timeout; other parts have their own lifecycles and durations. |
| “Changing readiness stops the application.” | That is a traffic-admission signal; context and process may keep running. |
| “HTTP graceful will wait for background queues too.” | Queues and non-request tasks need their own shutdown mechanisms. |
| “Endpoint stops the pod so Kubernetes will reduce replicas.” | Orchestration policy may restart the process or create a replacement replica. |
| “All servers return 503 during drain.” | Behavior for new connections and requests depends on server, protocol, and connections. |

## 14. Check your understanding

**An app does not expose the shutdown endpoint but configures graceful. When stopped via a properly handled signal, can it drain requests?**

Yes. The endpoint is not a prerequisite for the web server's graceful policy.

**An app exposes the shutdown endpoint but configures immediate. Does POST automatically switch the policy to graceful?**

No. The endpoint requests closing the app; web server policy must still be evaluated from actual configuration.

**Wait window is 20 seconds, yet runtime kills after 10 seconds. Can you rely on 20 seconds to guarantee a 15-second request completes?**

No. The external deadline can terminate the process before the internal budget is exhausted.

**Why shouldn't you use a load-balanced service endpoint to stop a specific replica?**

Because the management request may be routed to another replica. A control path identifying the exact target instance is required.

**A request already returned 202 and background tasks remain. Does web graceful wait for those tasks by default?**

No. You must manage executor or job lifecycles, including stopping new intake, waiting, cancelling, or handing off per contract.

**What indicates a reliable shutdown workflow?**

The stop trigger reaches the right process, new traffic is routed appropriately, in-flight work is handled within budget, resources close properly, and final outcomes are observable. An endpoint response is only one piece of evidence.

In Spring Boot Actuator, view the shutdown endpoint as a control path and graceful shutdown as the closing policy. Aligning these two pieces with readiness, background work, and platform deadlines gives rollouts predictable behavior rather than relying on the name of an endpoint.