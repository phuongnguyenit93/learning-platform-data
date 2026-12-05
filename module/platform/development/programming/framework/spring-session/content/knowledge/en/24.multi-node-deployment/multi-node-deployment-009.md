# Graceful Shutdown and Completing Session Saves Before Stopping

In a multi-instance Spring Session system, a node can be replaced during new-version deployments, scale-in events, or maintenance. If the process is stopped immediately while a request is in flight, `HttpSession` changes from that request may not yet have been written to Redis or JDBC. When a new or remaining node receives the next request, it reads stale state.

Graceful shutdown instructs the node to stop accepting new requests, wait up to a bounded timeout for in-flight requests to finish, and only then close the web server and dependent resources. With Spring Session, the goal is giving the filter and repository a chance to finish saving sessions before the application closes connections to the data store.

Graceful shutdown is not a command to "dump every in-memory session to the datastore." Sessions are persisted according to the request lifecycle and repository policy. Therefore, the proper approach is draining traffic, letting active requests finish, keeping Redis/JDBC and connection pools healthy throughout that drain, and only then terminating the process.

## Objectives

After this lesson, you will be able to:

- Explain why an in-flight request may not have finished saving its session when a node stops.
- Enable graceful shutdown in a Spring Boot application.
- Coordinate readiness, load balancers, Kubernetes, and termination grace periods.
- Set timeout budgets adequate for active requests and session save operations.
- Keep repositories, Redis/JDBC, and connection pools active until request draining finishes.
- Test session updates before, during, and after a node stops.

## 1. What Happens to Sessions When a Node Stops?

In a Servlet application, `SessionRepositoryFilter` wraps the request and response to map `HttpSession` to the Spring Session repository. A controller can call `setAttribute()` while processing the request, yet persisting data to the repository typically occurs when the response is committed or completes according to the filter and repository mechanics.

Example:

~~~java
@PostMapping("/checkout/step")
public String updateStep(
        HttpServletRequest request,
        @RequestParam String step) {

    request.getSession().setAttribute("checkoutStep", step);
    return "redirect:/checkout";
}
~~~

When the method calls `setAttribute`, the change is applied to the session bound to that request. The repository may not have finished writing to Redis/JDBC at the exact moment that line returns. The filter must complete the save step when the response commits.

If the process is forcefully killed while the controller is running or before the save finishes, the request may fail to persist the latest change. When the next request routes to another node, the repository returns the session with previously saved data.

Any session saved successfully beforehand remains in the shared data store after the node stops. There is no need for the old node to "export" all user sessions on shutdown. What needs protection are changes from active requests and in-progress save operations.

## 2. Request Lifecycle and When Sessions Are Saved

Typical Servlet flow:

~~~mermaid
sequenceDiagram
    participant Client
    participant Server as Web server
    participant Filter as SessionRepositoryFilter
    participant App as Controller/Service
    participant Repo as Spring Session repository
    participant Store as Redis/JDBC
    Client->>Server: Request
    Server->>Filter: Dispatch request
    Filter->>Repo: Load session by ID
    Repo->>Store: Read session
    Store-->>Repo: Saved data
    Repo-->>Filter: HttpSession
    Filter->>App: Run filter chain/controller
    App->>Filter: setAttribute and build response
    Filter->>Repo: Save changes on response commit
    Repo->>Store: Write session
    Store-->>Repo: Complete
    Repo-->>Filter: Save finished
    Filter-->>Server: Commit response
    Server-->>Client: HTTP response
~~~

Exact save timing depends on the repository and `FlushMode`. Under save-on-response/request modes, the filter must finish saving before the response is sent. If the repository uses immediate flush mode, some changes can be dispatched earlier, though that does not replace draining requests or make multi-step business operations atomic.

With WebFlux, `WebSession` follows the reactive request lifecycle. Repository operations must be chained into the reactive pipeline so the framework tracks completion or errors. Never invoke detached `subscribe()` calls and assume work will finish before the process shuts down.

## 3. How Does Graceful Shutdown Differ from Forced Termination?

| Shutdown Mode | Behavior | Impact on Requests and Sessions |
|---|---|---|
| Graceful shutdown | Stops accepting new requests and waits up to a limit for active requests to finish | Requests have a chance to finish the filter chain and save sessions |
| Forced termination | Process exits immediately or gets killed after timeout expires | In-flight requests can be cut mid-execution; unsaved session changes may be lost |
| JVM shutdown hook without drain | Runs only hooks/cleanup as the process exits | Does not guarantee the web server stopped accepting requests or sessions flushed |

Graceful shutdown works only if the stop signal is delivered in a handleable way, such as `SIGTERM` or a container stop command. `SIGKILL`, forced kills, or power loss give the application no chance to run shutdown lifecycle hooks.

A request running longer than the graceful shutdown timeout can still be terminated when the timeout expires. Hence request timeouts, shutdown timeouts, and platform termination grace periods must be coordinated.

## 4. Enabling Graceful Shutdown in Spring Boot

On Spring Boot versions supporting graceful shutdown, configure it in `application.yml`:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
~~~

Meaning:

- `server.shutdown: graceful` instructs the web server to stop accepting new requests and wait for active requests to finish during shutdown.
- `spring.lifecycle.timeout-per-shutdown-phase` sets the maximum wait per phase when shutting down `SmartLifecycle` beans.

Choose timeouts based on actual request processing durations rather than copying sample values into production. If typical requests finish within a few seconds while certain requests run longer, define explicitly which requests may drain and which need tighter timeouts.

Web server graceful shutdown is built into Spring Boot versions that support it; verify exact properties against your Boot version and embedded server. Different servers differ in internal details, so still test with the real container.

Do not rely solely on adding `@PreDestroy` to "save sessions." `@PreDestroy` is appropriate for releasing a bean's resources, but it does not hold a full list of active user sessions and does not replace `SessionRepositoryFilter`'s request-completion save flow.

## 5. Draining Traffic Before the Node Disappears

Application-level graceful shutdown handles requests already inside the node. The orchestration platform must also stop routing new requests to the terminating node.

A typical drain sequence involves:

1. Mark the node no longer ready to receive new traffic.
2. Wait for the load balancer, service discovery, or service mesh to update endpoints.
3. Send the shutdown signal to the application.
4. The web server stops accepting new requests and waits for active requests.
5. The filter finishes saving sessions; the repository still has active Redis/JDBC connectivity.
6. The Spring context closes beans and connection pools after required lifecycle phases stop.
7. The process exits within the platform's allotted grace period.

If steps 1 and 2 are skipped, the load balancer may keep sending requests to the node while it shuts down. Some requests may fail once the server stops accepting connections.

Readiness and liveness serve distinct purposes:

- Readiness signals whether the instance should receive traffic.
- Liveness helps the platform decide whether the process needs a restart.

Never use liveness to mark a draining node. A shutting-down node can still be healthy while no longer ready for new requests.

## 6. Deployment Example with Kubernetes

Kubernetes follows a Pod termination flow: the Pod is marked terminating, any `preStop` hook runs, and the container receives the termination signal; once `terminationGracePeriodSeconds` expires, the container can be forcefully killed. The `preStop` execution time counts inside the grace period budget.

Illustrative configuration example:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 70
      containers:
        - name: spring-session-app
          image: example/spring-session-app:1.0
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
~~~

Numbers are illustrative only. `sleep 5` provides a buffer so endpoint removals have time to propagate to routing components; it does not mark the application unready by itself and does not guarantee every load balancer has stopped sending requests.

`terminationGracePeriodSeconds` must exceed the combined time expected for the `preStop` hook, Spring Boot's request drain timeout, and a buffer for closing resources. In the example above, the total budget is 70 seconds; if the hook takes 5 seconds and Spring lifecycle may wait up to 45 seconds, the remainder covers resource teardown and operational variance.

In production:

- Ensure readiness probes accurately reflect traffic readiness.
- Verify how your cluster/service mesh removes endpoints when a Pod enters terminating state.
- Set `preStop` delay from measured propagation times; never assume 5 seconds fits every cluster.
- Set `terminationGracePeriodSeconds` long enough for the longest request permitted to drain.
- Test during scale-down and rolling updates, not only manual Pod deletion.

## 7. Coordinating Request Timeouts and Shutdown Timeouts

The shutdown timeout must be long enough for active requests to finish, yet not infinite. Align:

| Timeout | Purpose |
|---|---|
| Client/request timeout | Limits how long a client or gateway waits for a request |
| Application request timeout | Limits how long a handler/service is allowed to execute |
| Graceful shutdown timeout | How long the web server waits for active requests |
| Platform termination grace period | Total platform budget for hooks, drain, and process exit |
| Redis/JDBC timeout | Limits how long a session save waits on the data store |

If the database timeout exceeds the remaining shutdown budget, session saves can be severed when the platform kills the process. If request timeouts are unbounded or overly long, a hung request can keep the node terminating until the grace period expires.

Budget timeouts using this relationship:

~~~text
terminationGracePeriod
  >= preStop / endpoint propagation
   + graceful request drain
   + bean/resource shutdown
   + safety margin
~~~

Durations do not necessarily add strictly linearly on every platform, yet this provides a safe budgeting rule to avoid configuring a grace period shorter than the application requires.

## 8. Keeping Repositories and Data Stores Active Until Drain Completes

A request can save its session only while the repository and data store remain usable. During shutdown:

- Do not close `DataSource`, connection pools, or Redis connection factories before the web server finishes draining.
- Do not stop the shared Redis/database service simply because one application node is being replaced.
- Do not wipe the Redis namespace or truncate Spring Session tables inside a shutdown hook.
- Do not shut down schedulers or executors needed by active requests before those requests complete.
- If a bean manages background tasks, stop accepting new tasks and wait for running tasks under a bounded lifecycle timeout.

Inside the Spring context, lifecycle beans shut down by phase order. If implementing a custom `SmartLifecycle`, define its phase and implement `stop(Runnable)` to signal when shutdown finishes. Never block indefinitely inside the callback, and never assume ordering between beans without configuring or testing it.

With `@PreDestroy`, only release resources owned by the bean once components depending on it have stopped. Never use this hook to iterate over all sessions and call save manually: the repository manages sessions per request, and an active session might still be updated by another request.

## 9. Saved Sessions vs. In-Progress Session Updates

Distinguish two cases:

**Already-saved sessions:** Data lives in Redis/JDBC. When a node stops, other nodes continue reading the session by ID. The old node shutting down does not lose the session as long as the shared store remains up and TTL has not expired.

**Sessions currently being updated by a request:** The request has modified the session object, yet the end-of-request save has not completed. The node must drain the request so the filter/repository persists the data. If the request is killed or the save fails, the newest change may not reach the store.

Therefore, there is no need to "flush all sessions" when shutting down a node. What is needed is completing active requests holding unsaved changes and not closing the data store prematurely.

If using `FlushMode.IMMEDIATE`, some changes can be dispatched earlier per repository semantics. This can narrow the unsaved window, yet does not make multi-step flows atomic and does not eliminate the need for graceful shutdown.

## 10. Long Requests, Streaming, and Background Tasks

Not every request finishes quickly:

- Server-Sent Events or streaming responses may stay open for extended periods.
- WebSockets have their own connection lifecycle, unlike short request/response cycles.
- Spring MVC async requests may wait on `Callable`, `DeferredResult`, or background tasks.
- A handler may wait on an external service or process a large file.

If these connections keep the node busy, graceful shutdown can stall until the timeout expires. Define explicit policies: stop opening new streams, send close signals to clients, finish or cancel work cleanly, and let clients reconnect to a remaining node.

Never tie long-running background work to an HTTP request's lifecycle if that work must continue after a node is replaced. Offload the work to a durable queue or workflow engine; let the request enqueue the job and return a tracking ID. The session can hold a reference ID so the UI can query progress.

For background tasks that require orderly shutdown, use proper lifecycle hooks to stop accepting new tasks, wait for active tasks, or hand off work. Never assume `server.shutdown=graceful` automatically stops every custom application executor.

## 11. Multi-Node Deployments Without Disrupting Sessions

During a rolling deployment, new and old nodes can serve traffic concurrently for a time. To keep sessions uninterrupted:

- Nodes share the same Redis/JDBC repository.
- Cookie name, path, domain, SameSite, and session ID resolution are compatible.
- Namespace, serializer, schema, and timeouts are compatible across versions.
- Old nodes are drained before containers are killed.
- New nodes pass readiness before old node capacity drops below serving demand.

Do not clear the session store during deployments. Also do not change serializers or attribute structures in a way that prevents new nodes from reading sessions created by old nodes. If format changes are needed, roll out backward-compatible migrations or wait out existing session expirations according to plan.

Sticky sessions do not replace a shared repository. Even if the load balancer prefers pinning a client to one node, once that node shuts down, the client must be served by another node that reads the session from the shared store.

## 12. Testing Graceful Shutdown and Session Persistence

Tests should prove that in-flight requests complete and session updates remain readable after the node stops.

An integration scenario:

1. Start two application instances sharing a Redis or JDBC repository.
2. Send a request to instance A to create a session and obtain the cookie.
3. Send a request updating a session attribute; deliberately hold the request in flight using a test latch after the update but before the response finishes.
4. Send a graceful shutdown signal to instance A.
5. Verify instance A rejects new requests while allowing the in-flight request to complete within timeout.
6. Release the latch, let the request finish, and confirm a successful response.
7. Send a subsequent request with the same cookie to instance B.
8. Verify instance B reads the newly saved attribute value.

Additional test cases:

| Situation | Expected Result |
|---|---|
| Request finishes within drain window | Session is saved and the node stops cleanly |
| Request exceeds shutdown timeout | Platform may force-kill; application logs timeout and does not claim the request saved |
| Redis/JDBC stays healthy during drain | Session save operation completes |
| Session store disconnects during drain | Session save fails; metrics/logs clearly show the failure |
| Load balancer already removed the node | New requests route to remaining ready nodes |
| Remaining node reads old cookie | Saved session still loads successfully |
| Rolling deploy changes version | New node reads sessions created by old node |

Do not check only that the process exited cleanly. Verify the session state in the repository after the old node stops by querying through another node or a suitable API test.

## 13. Observing the Shutdown Process

Track key milestones:

- Timestamp when `SIGTERM` arrives or context close starts.
- Timestamp when readiness flips to stop receiving traffic.
- Timestamp when the web server stops accepting new requests.
- Active request count and drain duration.
- Count of completed, timed-out, or aborted requests.
- Redis/JDBC session write errors during shutdown.
- Connection pool shutdown timing and process exit timing.

Metrics and logs should include instance ID, deployment version, correlation ID, and phase name. Never log raw session IDs, cookies, tokens, or full session attributes.

If shutdowns frequently hit timeouts, investigate long requests, streams, exhausted pools, slow repositories, or undrained traffic. Simply raising timeouts can mask root causes and slow down rollouts.

## 14. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Final request loses session changes | Node was killed before response/filter finished saving | Enable graceful shutdown and allocate adequate drain budget |
| Node is stopping, yet LB keeps sending requests | Endpoint not removed or readiness ignores drain state | Coordinate readiness, endpoint propagation, and `preStop` |
| Session writes fail during shutdown | `DataSource`/Redis client closed too early or store unreachable | Keep repository and connection pools alive until after request drain |
| Pod gets `SIGKILL` before app finishes | `terminationGracePeriodSeconds` shorter than total needed time | Recalculate `preStop` + drain + cleanup + safety margin |
| Shutdown never completes | Long-lived streaming, WebSocket, or async requests | Set connection close policies, timeouts, and reconnect flows |
| `@PreDestroy` runs, yet sessions are lost | Hook does not replace per-request session save lifecycle | Let filter/repository finish; do not rely on hooks to flush all sessions |
| New node cannot read old sessions | Incompatible serializer, cookie, or schema | Use rolling-compatible changes and test mixed versions |
| Stopping a node loses all sessions | Using local in-memory repository instead of shared store | Use Redis/JDBC or an appropriate durable repository |

## 15. Pre-Deployment Checklist

- [ ] Enable `server.shutdown: graceful` on a supported Spring Boot version.
- [ ] Set `spring.lifecycle.timeout-per-shutdown-phase` based on realistic request times.
- [ ] Readiness and load balancer stop sending new requests to draining nodes.
- [ ] Platform termination budget exceeds hook, drain, and resource-teardown times.
- [ ] Redis/JDBC repositories and connection pools stay active until requests complete.
- [ ] Do not use `@PreDestroy` as a substitute for per-request session saving.
- [ ] Define separate policies for streaming, WebSockets, and long async requests.
- [ ] All nodes share the same store with compatible cookie and serializer settings.
- [ ] Integration tests send `SIGTERM` while a request is updating a session.
- [ ] Verified another node reads updated session values after the old node stops.
- [ ] Metrics/logs cover request draining, session write failures, and shutdown timeouts.
- [ ] Tested scale-down, rolling updates, and datastore failure scenarios.

Graceful shutdown gives Spring Session time to finish save operations tied to in-flight requests before a node exits. Stop routing new requests, enable Spring Boot graceful shutdown, allocate sufficient drain time, and keep the repository and Redis/JDBC connections open until the end of the lifecycle. Sessions already stored in the shared store continue serving on other nodes; what needs guarding are updates from unfinished requests. Verify by stopping a node mid-update and confirming another node reads the new value.
