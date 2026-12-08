# Impact of Redeployment on Sessions and Running Tasks

When deploying a new WAR to Apache Tomcat, replacing application code can directly affect logged-in users, pending HTTP requests, open WebSockets, and background tasks. A successful startup of the new application does not mean users were transitioned safely: an order writing to the database may be interrupted, sessions may lose data, or a job may rerun and send an email twice.

This lesson focuses on the **application lifecycle during reload, redeploy, or Tomcat instance changes**, managing `HttpSession` and in-progress work, and deployment workflows that reduce disruption in production environments. Details depend on the Tomcat version, Manager configuration, how tasks are created, and load-balancing infrastructure; therefore, distinguish default behaviors from capabilities requiring extra configuration.

## 1. At what levels can redeployment occur?

In Tomcat, a web application is a Context. Not every way of updating an application causes the same degree of disruption.

| Operation | Typical scope of impact | Impact to verify |
|---|---|---|
| Reload Context | Stops and reinitializes the Context, keeping the Tomcat JVM running | Application ClassLoader is recreated; requests and resources in the Context are affected |
| Undeploy then deploy WAR | Removes the old Context and creates a new Context | Sessions, endpoints, listeners, and work in the old Context may be terminated |
| Replace WAR in `appBase` with `autoDeploy` active | Tomcat detects changes and redeploys per Host mechanism | Transition window exists between old and new builds, depending on deploy method |
| Restart Tomcat instance | Affects every Context in the JVM | Connectors stop accepting traffic; sessions, requests, and tasks across all apps must be handled |
| Multi-instance rolling deployment | Replaces instances one by one behind a load balancer | Session affinity/failover and traffic draining determine user experience |
| Blue-green deployment | Shifts traffic between two instance groups | Old version stays alive during traffic cutover, yet sessions and tasks need a strategy |
| Tomcat parallel deployment | Multiple versions of the same Context path coexist | Old sessions can stay on old version; new sessions route per version rules |

`Reload`, `redeploy`, `restart`, and `rollout` cannot be treated as equivalent. When describing a change, state precisely which operation will occur and how many instances remain available.

## 2. What happens when the old Context is stopped?

A version transition can be pictured as follows:

~~~mermaid
sequenceDiagram
    participant User as Browser
    participant LB as Reverse proxy / LB
    participant Old as Old version Context
    participant Job as Old build background task
    participant New as New version Context

    User->>LB: Active request
    LB->>Old: Forward request
    Note over Old: Begin reload / undeploy
    Old->>Old: Stop accepting new work per deploy workflow
    Old->>Job: Request stop or hand off task
    Old-->>LB: Request completes or is interrupted
    Note over Old: Destroy/close Context resources
    Note over New: Initialize classloader, listeners, servlets
    LB->>New: New requests after traffic shift
    New-->>User: Response from new version
~~~

This diagram illustrates an ideal operational goal. If you simply overwrite a WAR and rely on auto-deploy, you cannot assume Tomcat will wait indefinitely for slow requests, background jobs, or WebSockets to finish. Running operations may terminate abnormally depending on work type and stop mechanism.

A new Context usually gets a new Web Application ClassLoader. Singletons, static fields, in-JVM caches, application schedulers, and in-memory objects from the old Context are not automatically transferred to the new build. Certain data may be restored if persistence/replication is properly configured, but that is a separate mechanism requiring testing.

## 3. Where is HttpSession stored and why can it be lost?

`HttpSession` represents user session state managed by the Servlet container within one web application. Data is commonly accessed via `session.setAttribute(...)` and `session.getAttribute(...)`.

Example:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "CART-123");
session.setAttribute("locale", "vi_VN");
~~~

Browsers typically store only the **session identifier**, such as the `JSESSIONID` cookie. The contents of `cartId` and `locale` are not automatically stored in that cookie; they live in the session store managed by Tomcat's Manager.

After the old Context is replaced, several outcomes are possible:

1. The old session is destroyed and subsequent requests create a new session. Users may have to log in again.
2. The session is restored from disk or a configured store, provided data and Java classes are compatible.
3. The session is found on another cluster instance via replication or an external session store.
4. The `JSESSIONID` cookie remains in the browser even though the server no longer holds that session; a cookie's presence **does not** prove the session is still valid.

An application should not treat `HttpSession` as the sole store for critical business data. Carts, orders, checkout progress, or valuable drafts belong in an appropriate persistent system, typically a database.

### Session existence differs from valid login state

Even if a session is restored, authentication details or permissions may have changed. Tokens, principals, roles, CSRF tokens, and security objects must be validated by the framework/application per policy. Do not assume deserializing a session suffices to maintain a secure login.

## 4. Session Manager and state preservation across restarts

Tomcat lets you choose a Session Manager. The ability to save/restore sessions depends on the Manager type, configuration, and stop conditions.

| Mechanism | Meaning | Limitations |
|---|---|---|
| In-memory sessions on a single instance | Fast access, simple | State lost if instance/Context is replaced without persistence |
| `StandardManager` with session persistence when configured appropriately | Can serialize sessions to disk and restore across normal stop/start or reload | Not guaranteed on abrupt kill; attributes must be serializable and compatible |
| `PersistentManager` + Store | Can save/passivate sessions to a store per management policy | Requires configuration, testing, store protection, and performance evaluation |
| Cluster replication such as `DeltaManager`/`BackupManager` | Copies session state among eligible cluster instances | Requires cluster setup; carries serialization, network, version compatibility, and failover constraints |
| Application/framework-managed external session store | Uses a shared external store such as database/Redis | Not built into every Tomcat; requires lifecycle, TTL, and security configuration |

Tomcat offers persistence and clustering options, yet merely naming a Manager does not guarantee sessions survive every redeploy. In particular, when Java class structures change, session data serialized by old-version classes may fail to deserialize in the new version.

### Example serialization compatibility issue

Suppose the old version saves an object into the session:

~~~java
public class CheckoutDraft implements java.io.Serializable {
    private static final long serialVersionUID = 1L;
    private String address;
}
~~~

The new version changes the class, package name, or field semantics. Without backward-compatible serialization design, reading the old session may fail or yield semantically invalid business state. `serialVersionUID` helps manage Java serialization version compatibility, but does not replace testing data semantics.

For sessions that must survive across versions, favor small, simple attributes with clear compatibility (user ID, cart ID, display preferences). Avoid storing `EntityManager`, JDBC `Connection`, `Thread`, `ServletContext`, non-serializable resources, or runtime-bound objects inside `HttpSession`.

### Do not confuse session persistence with durable business data

Session persistence is a UX helper; it is not a business transaction guarantee. If a process stops mid-order update, what matters is database consistency and proper retry handling, not merely restoring objects in `HttpSession`.

## 5. Sessions with multiple instances behind a load balancer

In a multi-Tomcat setup, load balancing can send subsequent requests from the same user to different instances.

**Session affinity** (*sticky sessions*) tries to keep subsequent requests from a user on the same instance. This lets apps using local sessions work normally while that instance stays up. However, if the instance is removed from the pool or dies, unsynchronized sessions are lost.

**Replication** or a **shared session store** lets requests on another instance locate the session, if properly configured and data-compatible. These mechanisms must still address update conflicts, sync latency, and Java class versions.

During a rolling deployment, verify concurrently:

- Does the load balancer maintain affinity?
- Does at least one instance stay ready to handle requests throughout the rollout?
- Are sessions shared/replicated, and is the data compatible across both versions?
- When draining an old instance, do sessions get a reasonable transition window?
- Do old and new versions share compatible database schemas and APIs?

Sticky sessions reduce session bouncing between nodes during normal operation, but cannot prevent disruption when the node holding the session is taken out of service.

## 6. Parallel deployment: keeping old versions for old sessions

Tomcat supports multiple versions of the same application on the **same context path** via the `##` WAR naming convention:

~~~text
webapps/
├── shop##20261101.war
└── shop##20261128.war
~~~

Both share context path `/shop`, yet the container distinguishes versions. In Tomcat's parallel deployment:

- Sessions bound to the old version can continue being served by that version.
- Requests without a matching session normally go to the latest version per Tomcat's selection rules.
- The old version must be retained until old sessions no longer need it, or until a controlled expiration/transition policy runs.

Diagram:

~~~text
/shop  ── session of 20261101 build ──> shop##20261101
       └─ new session              ──> shop##20261128
~~~

Parallel deployment helps reduce the impact of class or session schema changes. It does not convert old-version sessions into new-version sessions, nor keep old code forever. Track active sessions per version, decide when to undeploy the old build, and test behavior with multiple versions coexisting.

If the application shares a database, cache, queue, or filesystem, both versions must still remain compatible across those shared resources. Parallel deployment only addresses part of web application versioning.

## 7. What happens to in-flight HTTP requests?

A synchronous request assigned to a worker thread may be reading the body, executing a Servlet, querying the database, or writing the response. If the Context stops or the JVM exits before work finishes, outcomes depend on timing and stop behavior:

| Request state | Possible outcome | Risk |
|---|---|---|
| Waiting in proxy / newly connected | Rejected, connection closed, or retried on a healthy node | 502/503, timeout, retry needed |
| Inside Servlet waiting on database | May finish partially or be interrupted when Context/JVM stops | Client cannot tell whether transaction committed |
| Uploading a large file | Upload incomplete, connection dropped | Partial temp files or incomplete records |
| Streaming a response | Partial data returned before socket closes | Client receives truncated response |
| Request just committed transaction before sending response | Client sees timeout despite committed transaction | Retries may create duplicate records or payments |
| Request using `AsyncContext` | Async lifecycle may time out or cancel when Context stops | Callbacks do not run or response stays incomplete |

Tomcat has lifecycle hooks to stop Connectors and internal components, yet a simple redeploy is no guarantee every in-flight HTTP request finishes cleanly. To minimize disruption, coordinate draining at the load balancer and design endpoints to tolerate retries.

### Distinguishing HTTP response from business outcome

If `POST /orders` creates an order and the connection drops before the client receives `201 Created`, the client cannot conclude the request failed. Systems should support status checks or idempotency keys to avoid creating duplicate orders on retry.

Concept example:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Idempotency-Key: checkout-req-73ca
Content-Type: application/json

{"cartId":"C-123"}
~~~

The application stores the idempotency key and outcome in durable storage with a uniqueness constraint. When an equivalent request arrives again with the same key, the app returns the recorded result or current state instead of creating a new transaction. Adding the header without backend enforcement has no effect.

## 8. Async Servlets, SSE, and WebSockets during redeploy

**Async Servlets** use `AsyncContext` to free worker threads while waiting on other work. `AsyncContext` itself remains bound to the request/Context. When the Context stops, the container has no obligation to keep async requests alive across versions. Async processing improves thread efficiency; it does not make tasks durable.

**Server-Sent Events (SSE)** maintain long-lived streaming HTTP responses. When the instance stops, streams close. Clients need reconnect logic, and resuming from missed events requires event IDs and compatible server replay support.

**WebSocket** is a persistent connection after HTTP upgrade. When an application undeploys or the instance stops, WebSocket sessions close. Browsers/clients must detect close events, reconnect with backoff, and re-authenticate or restore subscriptions as needed.

Long-lived connection channels should not hold critical business data solely in connection memory. To prevent message loss, use durable storage, acknowledgments, and replay mechanisms. Reconnecting may land the client on a new version, so message schemas must stay compatible during rolling deployments.

## 9. In-app background tasks may continue, vanish, or duplicate

Applications can spawn work outside an HTTP request lifecycle:

- Periodic jobs via `ScheduledExecutorService`.
- Email or report generation tasks in an `ExecutorService`.
- Consumers reading messages from a broker.
- Custom threads created via `new Thread(...)`.
- Scheduler or framework library jobs.
- I/O callbacks running after the HTTP response has been sent.

When a Context stops, Tomcat invokes lifecycle callbacks, but cannot always safely halt every self-created thread in the application. A lingering thread can pin the old Web Application ClassLoader, causing **classloader leaks** across repeated redeploys. That thread may also access closed resources, write data using old-version logic, or duplicate work alongside the new version's scheduler.

Therefore, do not treat ad-hoc threads as reliable places for critical work. At a minimum, manage initialization and shutdown explicitly; for important jobs, offload tasks to a durable system independent of webapp lifecycles.

## 10. Managing Executors via ServletContext lifecycle

An application-specific Executor must be managed by a component with an explicit lifecycle. `ServletContextListener` is one choice for plain Servlet apps.

The following example creates a pool on Context startup and requests shutdown on Context destruction:

~~~java
package com.example.web;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public class WorkerLifecycle implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(4);
        event.getServletContext()
             .setAttribute("backgroundExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
             .removeAttribute("backgroundExecutor");

        if (executor == null) {
            return;
        }

        executor.shutdown(); // Stop accepting new tasks
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow(); // Interrupt running tasks
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This is a lifecycle example, not a complete production job system. A real pool needs bounded queues, rejection handling, error logging, tracking of unfinished tasks, shutdown deadlines, and avoidance of old classloader retention. `shutdownNow()` primarily sends interrupt signals; it cannot forcefully terminate every blocking operation or tasks that ignore interrupts.

Jobs must cooperate with shutdown:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Task task = nextTask();
    if (task == null) {
        break;
    }
    process(task);
}
~~~

This illustrates checking interrupts; `nextTask()` and `process()` must handle timeouts, interruption, retries, and resource closing themselves. Never use `Thread.stop()` to kill threads forcibly.

If the application uses a framework with a lifecycle manager, integrate with the framework's shutdown mechanism rather than spawning unmanaged pools.

## 11. When tasks must survive redeploy: decouple from the webapp

Suppose a user requests a report export taking 5 minutes. If the Servlet spawns an in-JVM thread and returns `202 Accepted`, then the WAR is replaced, the thread can vanish mid-flight. The client has a job ID with no way to recover progress.

A more resilient design:

~~~mermaid
flowchart LR
    C[Client] -->|POST generate report| A[Tomcat API]
    A -->|Write job record| D[(Database)]
    A -->|Enqueue job| Q[Durable queue]
    A -->|202 + jobId| C
    W[Separate worker] -->|Poll task| Q
    W -->|Write result and status| D
    C -->|GET /jobs/jobId| A
    A -->|Read status| D
~~~

Required principles:

- **Durability:** jobs and statuses are persisted before acknowledging receipt.
- **Idempotency:** the same job can be redelivered without corrupting state or duplicating side effects.
- **Acknowledgment:** workers acknowledge completion only after processing and persisting the final state.
- **Retry:** distinguish transient failures from permanent ones; configure retry limits and dead-letter policies.
- **Lease/visibility timeout:** if a worker stops mid-flight, another worker can reclaim the job.
- **Observability:** track queued, running, failed counts, and processing duration.
- **Compatibility:** new-version workers must read jobs created by old versions, or payloads must be versioned.

For flows that update a database and then publish a message, consider the **transactional outbox** pattern to avoid committing to the database without publishing to the queue before JVM shutdown. The outbox pattern also requires a publisher worker and idempotent handling; it does not automatically provide end-to-end exactly-once semantics.

## 12. Database transactions and side effects on shutdown

A request may produce side effects before sending its response: database writes, payments, emails, or external API calls. Stopping a Context does not roll back side effects that already occurred.

Example dangerous sequence:

1. Servlet creates an order in the database.
2. Transaction commits successfully.
3. JVM stops before sending the response.
4. Client times out and retries.
5. Application creates a second order if idempotency is missing.

A database transaction only covers operations within that transaction. Sending emails or calling payment gateways usually lies outside the database transaction and needs its own consistency strategy, such as outbox, processing states, and idempotency keys.

During rollouts, ensure old and new builds can work against the database simultaneously during the transition. When schemas change, apply **expand–migrate–contract**: add backward-compatible structures, deploy applications reading/writing appropriately, backfill data, and remove old structures only once no running version depends on them.

## 13. Graceful shutdown and connection draining

Controlled shutdown aims to stop accepting new requests, grant eligible work time to complete, and stop the instance within a defined deadline.

~~~text
Mark instance Not Ready
          |
          v
Remove from routing / start drain
          |
          v
Wait for short requests to finish
          |
          v
Stop taking new jobs, stop consumers / schedulers
          |
          v
Save checkpoints, release leases, close resources
          |
          v
Stop Context / Tomcat
          |
          v
Bring new version into traffic
~~~

A practical workflow with a load balancer:

1. Verify remaining nodes can absorb the load.
2. Put the target instance into a state that rejects **new requests** via readiness probes or load balancer deregistration.
3. Wait for load balancer propagation and monitor active requests/connections.
4. Allow short requests to complete within a drain timeout; handle large uploads, SSE, and WebSockets explicitly.
5. Stop taking new jobs; complete, checkpoint, or return pending tasks to the queue.
6. Stop Tomcat via the service manager; verify the process exits and resources are released.
7. Deploy the new artifact, verify startup, readiness, and smoke tests.
8. Return the node to service only once ready; repeat with the next node.

**Readiness** and **liveness** are distinct. Readiness indicates whether a node should receive new traffic. Liveness indicates whether a process needs to be restarted. Never use liveness failure as a routine drain mechanism because orchestrators may kill the process before in-flight requests finish.

Sudden JVM termination, orchestration shutdown timeouts, or host failures can bypass cleanup. Therefore, even with graceful draining, design retry-tolerant tasks and idempotent endpoints.

## 14. Distinguishing automatic reloads from controlled release workflows

Tomcat supports various deployment features, such as Host `autoDeploy`, `deployOnStartup`, `unpackWARs`, or Context `reloadable` depending on version.

- `reloadable=true` lets a Context reload when watched classes/libraries change; generally better suited to development than production.
- `autoDeploy=true` lets the Host watch artifact changes while Tomcat is running.
- `deployOnStartup=true` lets Tomcat deploy apps at startup.
- `unpackWARs=true` expands WARs into application directories.

Automatic mechanisms do not replace traffic draining or session/job management. In production, typically build immutable artifacts, stage WARs outside `appBase`, verify checksums, and transition releases via an observable, rollback-capable workflow.

If deploying via Tomcat Manager, enforce access controls and know which Context a command will reload or undeploy. Never expose administrative deployment features directly to the Internet.

## 15. Reference deployment scenario with two Tomcat instances

Assume a system has `tomcat-a` and `tomcat-b` behind a load balancer, both serving `/shop`.

Before deployment:

~~~text
User -> Load Balancer -> tomcat-a (v1)
                      -> tomcat-b (v1)
~~~

Goal: upgrade both to v2 with continuous availability:

1. Confirm v1 and v2 can share the database schema, session data, and APIs during transition.
2. Verify remaining capacity suffices for one node to carry traffic while the other drains.
3. Remove `tomcat-a` from the new-traffic pool; check active requests and session affinity.
4. Wait for eligible requests to complete, handle checkpointed/queued jobs, stop `tomcat-a`.
5. Deploy WAR v2, start it, and run config/health/readiness/smoke tests.
6. Add `tomcat-a` v2 to the pool and monitor error rate, p95 latency, active sessions, and database pool.
7. Repeat the same steps for `tomcat-b`.
8. Continue observing the new version; clean up old artifacts only after the rollback window ends.

If sessions live only in local memory without session migration, users pinned to `tomcat-a` can still lose their sessions when that node is removed. Rolling deployment preserves overall serving capacity when executed properly, yet **does not automatically preserve sessions** for every user.

If jobs are started by in-webapp schedulers, prevent v1 and v2 from running the same schedule and duplicating work. Use a separate scheduler/worker, leader election, lease-based distributed locks, or appropriate single-execution controls.

## 16. Monitoring during and after redeploy

Monitor metrics across the proxy, Tomcat, application, and dependencies:

| Category | Metrics to observe | Meaning |
|---|---|---|
| Users | Re-login rate, session invalidations, CSRF errors | Detects lost sessions and transition errors |
| HTTP | 5xx, 502/503, timeouts, resets, active requests | Surfaces disruptions and interrupted requests |
| Tomcat | Current threads busy, request processing time, Context deploy logs | Detects thread saturation and init errors |
| Session Manager | Active sessions, session creation/expiration, replication/persistence errors | Evaluates session retention |
| Async/WebSocket | Pending async, reconnect rate, connection close reasons | Detects dropped long-lived connections |
| Jobs | Queue depth, retries, duplicates, in-progress, dead letters | Detects lost or duplicated jobs |
| Database | Connection pool, lock waits, transaction rollbacks, deadlocks | Monitors side effects during rollout |
| JVM | Heap, GC, thread count, classloader leak warnings | Detects unreleased resources |

JMX provides metrics for `ThreadPool`, `GlobalRequestProcessor`, and `Manager`, though exact `ObjectName`s/attributes must be checked against your Tomcat version and configuration. Combine access logs with tracing and correlation IDs to pinpoint which requests were interrupted during deploy.

Tomcat can log warnings about threads, `ThreadLocal`s, or JDBC drivers not released by the application when a Context stops. Treat those as signals to fix resource lifecycles rather than ignorable log noise.

## 17. Staging verification exercise

Create a test application with a session attribute and a long-running endpoint:

~~~java
@WebServlet("/session-test")
public class SessionTestServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession();
        Integer count = (Integer) session.getAttribute("count");
        int next = count == null ? 1 : count + 1;
        session.setAttribute("count", next);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("count=" + next);
    }
}
~~~

This example needs `jakarta.servlet.annotation.WebServlet`, `jakarta.servlet.http.*`, and `java.io.IOException` imports on Tomcat 10.1; on Tomcat 9, use `javax.servlet.*`.

Use a cookie jar to retain the same session across requests:

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  http://localhost:8080/myapp/session-test
curl -i -c cookies.txt -b cookies.txt \
  http://localhost:8080/myapp/session-test
~~~

Expected results before redeploy are `count=1`, then `count=2`. After redeploying in staging, call the URL again with the same cookie jar. If `count` resets to 1, the old session was not restored along that path. If `count` keeps incrementing, inspect the Manager/session store to confirm what preserved state, then test both graceful stops and controlled abrupt stops.

To test long requests, build an endpoint simulating work with timeouts and log start/end timestamps. During drain/redeploy, observe returned statuses and recorded side effects. Never use financial transactions or real production data for disconnect testing.

Test separately:

- Context reload and WAR redeploy.
- Graceful Tomcat restart and abrupt instance termination.
- Short requests, large uploads, async requests, SSE, and WebSockets.
- Background jobs exceeding the drain window.
- Sessions on a node removed from the load balancer.
- Concurrent V1/V2 with differing schemas and serialization.
- Rollback behavior when V2 health checks fail.

## 18. Common failure diagnosis table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Users logged out right after deploy | Sessions lived only in old Context/JVM memory; persistence inactive | Check Session Manager, affinity, replication; store minimal required data |
| Browser holds `JSESSIONID` yet cart is empty | Cookie no longer maps to a populated session | Check session store, timeout, app/context path, version |
| `InvalidClassException` restoring session | Incompatible class/`serialVersionUID` | Check serializer, class versions, and migration strategy |
| `POST` request times out yet order exists | Transaction committed before response was cut off | Idempotency keys and status lookup endpoints |
| Emails sent twice after rollout | Job retried or schedulers on both versions ran | Unique job IDs, idempotent workers, scheduler coordination |
| WebSockets close on deploy | Context or instance stopped | Reconnect/backoff and subscription/event recovery |
| Thread leak warning on undeploy | Background task/thread pool/`ThreadLocal` not cleaned up | Manage Executor lifecycle, interrupts, close resources |
| 502/503 during rolling deployment | Node not ready, LB did not drain, or insufficient capacity | Check routing, health probes, drain timeouts, and headroom |
| Session works on node A but lost on node B | Local sessions only without affinity/replication | Check LB cookies, session store, cluster config |
| V1 fails after database migration | Backward-incompatible schema change | Expand–migrate–contract and coordinate rollout |
| Job stuck after restart | "Running" state lacks lease/recovery | Lease timeouts, checkpoints, and task reclamation |

Do not rush to increase HTTP timeouts or `maxThreads` when errors appear post-deploy. Correlate WAR/Context replacement timestamps, lifecycle events, session state, and background system logs.

## 19. Pre-release checklist

- [ ] Identified whether the operation is reload, redeploy, restart, rolling, blue-green, or parallel deployment.
- [ ] Documented where sessions live and whether they survive the operation.
- [ ] Verified serialization, deserialization, and cross-version session compatibility if persistence/replication is used.
- [ ] Evaluated session affinity and failover behavior across multiple nodes.
- [ ] Defined handling for in-flight requests, large uploads, async requests, SSE, and WebSockets.
- [ ] Configured drain timeouts and shutdown deadlines suited to the workload.
- [ ] Stopped accepting new jobs and planned completion, checkpointing, or queue return.
- [ ] Critical tasks have durable storage, retries, idempotency, and queryable status.
- [ ] Schedulers across versions cannot generate duplicate work.
- [ ] Listeners/Executors/drivers/caches clean up lifecycles cleanly on Context destruction.
- [ ] APIs and database schemas remain compatible between v1 and v2 during transition.
- [ ] Load balancer, readiness, and health checks have been tested.
- [ ] Smoke tests exist for login, cart, checkout, email sending, and critical endpoints.
- [ ] Explicit rollback thresholds defined for 5xx, timeouts, session errors, and job failures.
- [ ] Tested both rollout and rollback in staging with active requests, sessions, and jobs.

Redeploying a Tomcat application is more than swapping a WAR file. The old Context has its own lifecycle, sessions may reside in memory or stores depending on configuration, long requests can be interrupted, and background tasks require explicit stop and recovery mechanisms. By designing sessions carefully, decoupling long-running work from webapp lifecycles, draining traffic, and enforcing idempotency, teams can transition versions more safely while protecting data and user experience.
