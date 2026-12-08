# Draining Traffic Before Terminating the Process

A Java application running on **Apache Tomcat** may simultaneously process hundreds of HTTP requests, hold WebSocket connections, manage `HttpSession` state, borrow JDBC connections via a JNDI `DataSource`, and run background tasks. If you kill the process immediately upon triggering a deploy or scale-in, active connections get severed mid-flight; users see 502/503 errors, writes fail ambiguously, or client retries create duplicate charges.

Safe termination in multi-instance systems is not "send SIGTERM and hope everything finishes in time"—it is an **ordered choreography: stop sending new traffic to the instance → let in-flight work finish → send the process stop signal → clean up resources → verify exit**.

This lesson belongs to the **Services and Containers** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, extending Tomcat architecture and operations as a Java servlet container—from Connectors, Servlet lifecycles, and WAR deployment to sessions, JNDI, TLS, logging, monitoring, performance, and production incidents. The direct focus is **ordered traffic draining before process termination** across standalone Tomcat, embedded Tomcat, Docker, Kubernetes, and systemd.

After completing this lesson, you can design graceful shutdown with a clear time budget, distinguish load balancer draining from Tomcat lifecycle stop, handle long requests/WebSockets/async tasks, configure probes and container signals, test failover under load, and write rollback runbooks.

> Signal-sending and instance-termination commands in this lesson are strictly for environments you own and are authorized to test. Never inject faults or stop production outside approved change plans.

## 1. Why Must Traffic Be Drained Before Stopping Tomcat?

Suppose three Tomcat instances sit behind a reverse proxy:

~~~mermaid
flowchart LR
    Users["Users"]
    LB["Reverse proxy / Load balancer"]
    A["Tomcat A"]
    B["Tomcat B"]
    C["Tomcat C"]
    DB[("Database")]

    Users --> LB
    LB --> A
    LB --> B
    LB --> C
    A --> DB
    B --> DB
    C --> DB
~~~

A checkout request may travel through:

~~~text
Client -> LB -> Tomcat B -> Servlet -> JNDI DataSource -> Database
                          |
                          +-- still awaiting transaction commit
~~~

If Tomcat B's container is destroyed abruptly:

1. The TCP connection from the LB may reset or close prematurely.
2. The client does not know whether the request committed.
3. The LB may retry depending on config; the client may retry too.
4. If the request lacks idempotency, the system risks creating duplicate orders.
5. Local `HttpSession` state on B cannot be recovered without a shared session store/replication.
6. Metrics spike 502/503/504 even while the remaining Tomcat nodes are healthy.

**Graceful shutdown** minimizes disruption by halting new work on the departing node. However, it cannot turn an uncommitted HTTP request into a durable transaction, cannot replace idempotency, and cannot keep WebSockets alive forever.

### 1.1. A Live Process Should Not Always Receive Traffic

Tomcat B can stay alive long enough to finish active requests while **no longer accepting new ones**. Separate:

- **Liveness:** is the process running or stuck unrecoverably?
- **Readiness:** should routing layers send new requests to this instance right now?
- **Draining:** the instance is finishing existing work and preparing to leave the pool.
- **Termination:** the JVM/container process stops and releases resources.

Never equate `readiness=false` with "kill the JVM immediately".

### 1.2. Shutdown Goals

| Goal | Verification criterion |
|---|---|
| Accept no new work | LB/Service stops selecting the draining node |
| Finish in-flight work | Remaining requests complete within timeout |
| Preserve business correctness | Zero lost or duplicated transactions beyond contract |
| Clean up resources | Executors, JNDI pools, sockets, and hooks close cleanly |
| Protect surviving capacity | Remaining nodes do not overload |
| Bound shutdown time | Shutdown never hangs indefinitely |
| Maintain observability | Logs, metrics, timestamps, and stop reasons captured |

### 1.3. Graceful Does Not Mean Absolute Zero Errors

If a request runs past the grace budget, the process still faces forced kill. Client disconnects, sudden node failures, and network partitions also bypass draining.

Combine **timeouts, bounded retries, idempotency, load balancing, and business state recovery**.

## 2. Standard Sequence: Direct Traffic Away First, Then Turn Off the Engine

~~~mermaid
flowchart TD
    Healthy["READY: instance serving"]
    Drain["Mark DRAINING / refuse new traffic"]
    Remove["LB / Service endpoint updates routing"]
    Wait["Wait for in-flight requests and valid background work"]
    Signal["Send SIGTERM / stop JVM once"]
    Cleanup["Tomcat lifecycle stop, close resources"]
    Exit["JVM exit, verify process gone"]
    Force["Controlled escalation if deadline exceeded"]

    Healthy --> Drain
    Drain --> Remove
    Remove --> Wait
    Wait --> Signal
    Signal --> Cleanup
    Cleanup --> Exit
    Cleanup -->|"Deadline exceeded"| Force
    Force --> Exit
~~~

A minimal summary of the rule:

~~~text
1. ANNOUNCE DRAIN
2. REMOVE FROM ROUTING
3. WAIT FOR PROPAGATION AND IN-FLIGHT REQUESTS
4. TERMINATE PROCESS GRACEFULLY
5. VERIFY EXIT AND SERVICE HEALTH
6. FORCE ONLY IF TIMEOUT / SAFETY POLICY REQUIRES
~~~

Environments may **interleave steps 3–4**: Kubernetes marks a Pod terminating and sends SIGTERM under one shared grace deadline; Spring Boot graceful shutdown triggers upon SIGTERM. What matters is not executing a literal six-line script everywhere, but **never cutting off the process before traffic and active work have a fair window to finish**.

### 2.1. Why Is Propagation Time Needed?

Control-plane decisions do not reach every data-plane component instantly:

- Load balancers run periodic health check intervals.
- Ingresses/proxies take time to reload upstream lists.
- DNS and service discovery caches lag.
- Sidecars/meshes may hold persistent backend connections.
- Upstream HTTP keep-alive TCP sockets remain open.
- Some clients bypass the LB and call node IPs directly.

A status flip at T0 does not prove zero incoming requests arrive at T0+1ms.

### 2.2. Drain Is Not Stop

**Drain:** changing routing policy for new requests entering an instance—via LB deregistration, readiness, service discovery, or an app drain flag.

**Stop:** invoking JVM/Tomcat shutdown lifecycles to close Connectors, Contexts, pools, and executors.

Without app/proxy integration, calling **`Tomcat.stop()` alone** does not coordinate external LBs or Kubernetes endpoints.

### 2.3. Verify Across Three Layers

| Layer | Question |
|---|---|
| Control plane | Was the node removed from the routing pool? |
| Data plane | Are new requests actually stopping at this node? |
| Application | How much in-flight work remains, and did it finish cleanly? |

Seeing a Pod's readiness badge flip color is not proof that the app drained every request.

## 3. Defining "New" vs. "In-Flight" Requests

In HTTP servers, several distinct connection/request concepts exist:

- **New TCP connection:** a freshly accepted socket.
- **Existing keep-alive connection:** an older socket delivering another HTTP request.
- **HTTP/2 connection:** one TCP connection carrying multiple streams.
- **In-flight HTTP request:** a request already handed to the app awaiting completion.
- **Servlet async request:** a request that left its initial worker thread yet has not completed.
- **Long polling/SSE:** intentionally long-lived HTTP responses.
- **WebSocket:** post-upgrade bidirectional channel with its own lifecycle.
- **Background job:** execution decoupled from any HTTP request.

Draining **new TCP connections** alone fails if proxies continue sending requests over existing keep-alive connections.

### 3.1. Why Does Traffic Still Arrive After the LB Drops the Node?

Possible reasons:

1. Endpoint updates have not propagated to every proxy instance.
2. LB retries/requests selected the upstream right before T0.
3. Reused keep-alive connections continue sending HTTP/1.1 requests.
4. New or open HTTP/2 streams run over an existing connection.
5. Clients call backend Pod/VM IPs directly.
6. Background workers/callbacks hit an internal route directly.

Measure **requests started after the drain marker** separately from requests already executing before it.

### 3.2. Never Cut Off Responses Before Business Completion

Especially on `POST /checkout`, if the app commits to the DB and loses the response, the client sees an unknown outcome. Endpoints need idempotency keys or transaction IDs so client retries resolve cleanly.

Graceful shutdown reduces how often this happens; **idempotency and durable storage** keep data consistent when it still occurs.

## 4. Estimating the Shutdown Time Budget

A practical grace budget covers:

\[
T_{\text{total}}
\gtrsim
T_{\text{route propagation}}
+
T_{\text{in-flight drain}}
+
T_{\text{cleanup}}
+
T_{\text{margin}}
\]

This is a pragmatic planning rule, not an exact mathematical bound. Phases overlap partially, and exact timing depends on orchestrator, proxy, and app shutdown ordering.

**Hypothetical** example:

| Phase | Illustrative budget |
|---|---:|
| Propagation to LB/Service | 12 seconds |
| Finishing remaining requests | 35 seconds |
| Container/JVM cleanup | 15 seconds |
| Safety margin | 13 seconds |
| Total | 75 seconds |

This system might configure a 90-second termination window, tuned after measurement. Never copy a 90-second budget onto a service whose normal requests last minutes.

### 4.1. Individual Timers to Account For

- LB deregistration delay.
- Readiness probe interval/threshold.
- Ingress/controller propagation lag.
- Proxy upstream idle/request timeouts.
- App graceful shutdown phase timeout.
- Longest expected legitimate request.
- Transaction/job cancellation timeout.
- Container/runtime grace deadline.
- systemd `TimeoutStopSec` or Kubernetes `terminationGracePeriodSeconds`.
- Sidecar shutdown ordering if using a service mesh.

**Outer timeouts must not be shorter than the budget granted to inner phases**, unless intentionally configured as a fail-safe cutoff.

### 4.2. The Clock May Start Before SIGTERM Arrives

In Kubernetes, Pod `terminationGracePeriodSeconds` spans both the `preStop` hook and the termination signal. A long `preStop sleep` consumes time meant for JVM shutdown.

With a 60-second grace period and a 50-second `preStop` sleep, the app gets only ~10 seconds to clean up—not 60 + 50 seconds.

### 4.3. Never Wait Forever

A hung request, endless WebSocket, or stuck background job cannot keep a Pod alive indefinitely. Enforce finite deadlines, logging, cancellation, and business recovery for incomplete work.

## 5. Readiness, Liveness, and Startup Probes

Probes play distinct roles, especially when draining an instance:

| Probe | Question answered | During drain |
|---|---|---|
| Liveness | Did the JVM hit an unrecoverable failure? | Usually stays OK while draining |
| Readiness | Should the instance accept new requests? | Flips `NOT_READY` or removes backend |
| Startup | Has the app initialized enough for health checks? | Not the primary drain control |

### 5.1. Never Fail Liveness Just to Drain

Returning HTTP 500 from liveness to force draining prompts Kubernetes or supervisors to think the process crashed and restart it prematurely—killing active in-flight requests.

**Readiness governs new work; liveness governs whether the process needs restarting.**

### 5.2. Readiness Must Reflect the Real Application

Tomcat's ROOT page returning 200 proves nothing about `/orders`, the JNDI `DataSource`, or auth filters.

Readiness should cheaply verify prerequisites for accepting new requests without creating side effects.

### 5.3. Keep Heavy Dependencies Out of Liveness

Calling a DB in every liveness probe turns a DB outage into simultaneous fleet-wide Pod restarts. Depending on architecture, dependency health belongs in readiness or alerting—not liveness.

## 6. Drain Flags in Java Servlet Applications

A practical pattern maintains a **draining state** for readiness; during rolling updates, a trusted control path flips this flag before stopping the process.

~~~java
package com.example.lifecycle;

import java.util.concurrent.atomic.AtomicBoolean;

public final class DrainState {
    private final AtomicBoolean draining = new AtomicBoolean(false);

    public void beginDrain() {
        draining.set(true);
    }

    public boolean isReady() {
        return !draining.get();
    }
}
~~~

A readiness Servlet reads this state:

~~~java
package com.example.lifecycle;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public final class ReadinessServlet extends HttpServlet {
    private final DrainState state;

    public ReadinessServlet(DrainState state) {
        this.state = state;
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        if (!state.isReady()) {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.getWriter().write("DRAINING");
            return;
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.getWriter().write("READY");
    }
}
~~~

This uses Jakarta Servlet API for Tomcat 10.1+. On Tomcat 9, Servlet types reside under **`javax.servlet`**. These two classes illustrate state management; wiring and drain-trigger endpoints must be designed separately.

### 6.1. When Is `beginDrain` Called?

An **authenticated, internal-only** control path calls `beginDrain` before deregistering/stopping the node, or the orchestrator/app framework emits a lifecycle event flipping readiness.

Never expose a **public, unauthenticated `POST /drain`** allowing any client to knock instances out of service. Draining is a restricted control-plane operation.

### 6.2. Call `beginDrain` Before Context Destruction

Setting `draining=true` only inside `ServletContextListener.contextDestroyed()` flips readiness too late for LBs to detect and stop routing before the Context shuts down.

Early draining is a **distinct operational phase**, not merely the final Servlet teardown callback.

### 6.3. Keep State Ownership Consistent

Using an instance-scoped `DrainState` avoids static flag leaks across Contexts or redeploys. In real apps, inject the **same `DrainState` instance** into `ReadinessServlet` and the drain controller with proper thread-safety and lifecycle.

## 7. Pairing Draining with Request Accounting

A valuable metric is the count of **active HTTP requests** on the instance, beyond merely counting Tomcat threads.

Example Servlet Filter tracking synchronous requests:

~~~java
package com.example.lifecycle;

import jakarta.servlet.*;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

public final class InFlightFilter implements Filter {
    private final AtomicInteger active = new AtomicInteger();

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain) throws IOException, ServletException {
        active.incrementAndGet();
        try {
            chain.doFilter(request, response);
        } finally {
            active.decrementAndGet();
        }
    }

    public int getActive() {
        return active.get();
    }
}
~~~

**Important:** this example counts only synchronous filter traversal; it **does not accurately track end-to-end Servlet asynchronous requests**. When a request calls `startAsync()`, the filter chain returns before the async response finishes.

### 7.1. Async Accounting Requires `AsyncListener` or Proper Instrumentation

For Servlet async requests, track lifecycle through **`onComplete`/`onError`/`onTimeout`** via `AsyncListener` or async-aware instrumentation. Handle async dispatches carefully so counters are neither double-incremented nor double-decremented.

Never gate termination on `active==0` if the counter misses async or streaming requests.

### 7.2. Request Accounting Is Not WebSocket Accounting

After a WebSocket upgrade handshake, the connection leaves the normal HTTP request lifecycle. Maintain separate connection registries or instrumentation for WebSockets, SSE, and long polling.

### 7.3. Drain Completion Criteria

Pick practical completion rules:

- In-flight HTTP requests drop to 0.
- Remaining valid requests complete within an explicit deadline.
- Async operations finish or cancel safely.
- Long-lived connections receive protocol close/reconnect signals.
- Background tasks checkpoint, cancel, or finish.
- On drain deadline expiry, log remaining open work explicitly.

Never pick an idealistic criterion (`0` open sockets) that can never pass while long-lived WebSockets stay connected.

## 8. Tomcat Connector Pause, Stop, and Lifecycle

Tomcat offers built-in Connector and lifecycle operations:

- **`pause`/`resume`** on Connector/protocol handler per API/version config.
- **`stop`** on Connector/Service/Server/Context during Tomcat shutdown.
- **`destroy`** releasing resources post-stop.

These actions **do not automatically remove the backend from a load balancer**.

### 8.1. Why Not Pause the Connector Too Early?

If an orchestrator stops the Connector before proxies stop routing new traffic, incoming requests fail or stall depending on connector/protocol behavior. Pausing a listener also leaves the LB's upstream pool unchanged.

Prefer **deregister/readiness first**, confirm incoming arrivals dropped, then let Tomcat/the launcher execute shutdown cleanly.

### 8.2. Tomcat Configs May Use a Shared Executor

When a Connector uses a shared Executor, thread metrics/limits live on the Executor rather than the Connector alone. Track in-flight requests directly during drains instead of inferring load from one `maxThreads` attribute.

### 8.3. NIO/HTTP2 and Keep-Alive Differ

One TCP connection can carry sequential HTTP/1.1 requests; HTTP/2 multiplexes concurrent streams on one connection. Stopping acceptance of *new TCP connections* does not stop *new HTTP requests* on existing sockets.

Test with your actual protocol and proxy: active requests, new requests on reused connections, server-initiated close, and timeouts.

## 9. JVM SIGTERM, Shutdown Hooks, and SIGKILL

Unix environments commonly use:

- **SIGTERM:** requests orderly process termination; JVM executes registered shutdown hooks.
- **SIGKILL:** kernel terminates immediately without letting JVM hooks run.
- **SIGINT:** typically sent via terminal Ctrl+C.

### 9.1. Signals Must Reach the Real Java Process

When a shell wrapper launches Java without forwarding signals, the container receives SIGTERM while the JVM stays oblivious until the grace period expires and force-kill fires.

**Best practice:** use an exec-form `ENTRYPOINT`, a wrapper ending with **`exec java ...`**, or a tested init process that forwards signals and reaps child processes.

### 9.2. JVM Shutdown Hooks Must Not Run Unbounded Tasks

Shutdown hooks must be short, thread-safe, avoid calling already-stopped resources, and never deadlock against other stopping threads.

A hook blocking forever on a hung external API stalls JVM shutdown until the container gets force-killed.

### 9.3. Do Not Assume Every Stop Command Runs the Exact Same Hook

Calling JMX lifecycle stop, hitting Tomcat's shutdown port, sending OS SIGTERM, or stopping a framework ApplicationContext can follow different paths.

Standardize on **one primary shutdown path** and test final state rather than mixing uncoordinated stop mechanisms.

### 9.4. SIGKILL Is Escalation, Never Graceful Shutdown

On SIGKILL, `finally` blocks, shutdown hooks, and JVM cleanups are skipped. Reserve it strictly for timeout escalation or emergency runbooks, and engineer business recovery to survive sudden crashes.

## 10. Standalone Tomcat, catalina Scripts, and the Shutdown Port

In standalone Tomcat, **`catalina.sh`/`catalina.bat`** or service wrappers handle start/stop according to launch mode.

### 10.1. `catalina.sh stop` and the Shutdown Port

Traditionally, `stop` sends a shutdown command to the local **Server shutdown port** in `server.xml`:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service/Engine/Host/Connector -->
</Server>
~~~

This is a **syntax snippet**, not a recommended production configuration. If using the shutdown port, keep it isolated from untrusted networks within the instance's trust boundary.

### 10.2. Disabling the Shutdown Port in Containers

Many containerized setups configure:

~~~xml
<Server port="-1">
    <!-- Service/Engine/Host/Connector -->
</Server>
~~~

With the shutdown port disabled, **`catalina.sh stop` cannot use the shutdown socket**. For foreground Tomcat in containers, stopping relies on container runtime signals sent to the JVM.

### 10.3. `catalina.sh run` and Signal Lifecycles

In foreground mode, verify the JVM directly receives SIGTERM and executes Tomcat shutdown hooks per launcher/config.

Never expose a public shutdown port just to invoke stop scripts remotely.

### 10.4. Standalone Tomcat Still Requires LB Draining

Even when `catalina.sh stop` shuts Tomcat down cleanly, it **does not tell external proxies to deregister the backend in time**. Always drain per your LB/service discovery policy before issuing stop.

## 11. Embedded Tomcat: Who Owns the Lifecycle?

When Tomcat is embedded in a Java application, the launcher or framework owns the lifecycle.

Bare embedded skeleton:

~~~java
import org.apache.catalina.startup.Tomcat;

Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/embedded-work");

// Add Context/Servlet and deployment config here.

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

This is a skeleton only: without a Context, it does not represent a complete webapp deployment.

### 11.1. Stopping Under Framework/Launcher Ownership

When the app instantiates Tomcat directly, the lifecycle owner coordinates:

1. Start draining at the application/LB layer.
2. Wait a bounded duration for active requests/jobs.
3. Trigger lifecycle stop along the designed path.
4. Clean up app-owned resources outside Tomcat.
5. Ensure process termination.

Never call **`System.exit(0)`** from a public HTTP handler to "shut down Tomcat", as that cuts off requests and bypasses authorization and coordination.

### 11.2. Embedded Apps Do Not All Work Identically

Spring Boot adds its own lifecycle and auto-configuration; a bare embedded Tomcat app will not read Spring Boot properties like `server.shutdown` automatically.

### 11.3. Stopping the App Does Not Undo Committed Durable Data

JNDI DataSources, HTTP Connectors, sessions, and background threads need clean shutdown; uncommitted database transactions roll back per DB/pool behavior. Side-effecting jobs need checkpoints/idempotency instead of trusting shutdown hooks to complete everything.

## 12. Spring Boot with Embedded Tomcat: Graceful Shutdown Configuration

In a Spring Boot Servlet app with embedded Tomcat, configure graceful shutdown as supported by your Boot version.

Example `application.yml` on compatible Boot releases:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**`45s` is an example** duration for one Spring Boot shutdown lifecycle phase—not the total budget of a rolling deployment, and it excludes external propagation lag.

### 12.1. What Does Spring Boot Do During Shutdown?

In Spring Boot versions supporting graceful shutdown, the ApplicationContext lifecycle asks the embedded web server to **stop admitting new requests and wait for in-flight requests per shutdown policy** before closing the context.

Exact error status/connection-closing behavior for new requests differs by container and protocol; verify Tomcat Connector behavior on your target version and proxy path.

### 12.2. Limitations of `server.shutdown=graceful`

This setting **does not know**:

- Whether the external load balancer dropped the Pod yet.
- Whether the ingress updated its upstream list.
- Which clients still hold WebSockets.
- Whether background queue consumers finished checkpointing.
- Whether an in-flight `POST` awaiting DB commit can retry safely.

Spring Boot graceful shutdown is therefore **only one phase** of end-to-end draining.

### 12.3. Spring Boot Actuator Readiness

With Actuator and readiness probes enabled, the endpoint is normally:

~~~text
GET /actuator/health/readiness
~~~

Context paths, dedicated management ports/paths, or security rules alter this URL. Readiness works only when traffic routers poll the **exact endpoint** backed by accurate readiness logic.

Configure dependency-aware health indicators so they never trigger liveness restart storms. Never assume Actuator is exposed or open on the right endpoint in every project.

### 12.4. When Does Readiness Flip to Refusing Traffic?

Spring Boot updates availability/readiness when the context begins closing. If that happens only upon SIGTERM right before shutdown proceeds, the LB may not propagate the update in time.

For strict SLAs, trigger **early draining** via orchestration/LB before SIGTERM, or pair with a tested `preStop`/termination protocol to create propagation room.

### 12.5. Spring Boot Background Work

`@Scheduled` jobs, `@Async` tasks, custom Executors, Kafka/Rabbit consumers, and queue workers have their own shutdown lifecycles. `server.shutdown=graceful` does not manage arbitrary workers outside the web server.

Stop message broker intake, wait/ack/checkpoint active jobs, and configure bounded termination timeouts on task executors per service lifecycle.

## 13. Docker: Stopping Containers and Delivering Signals to the JVM

Container runtimes send a termination signal and kill the process if it fails to exit before the deadline.

Example on an authorized **staging** container:

~~~bash
docker stop --time 90 orders-staging
~~~

This asks Docker to stop the container with an illustrative 90-second grace timeout. The initial signal follows `STOPSIGNAL`/runtime config (normally SIGTERM); on expiry, Docker sends SIGKILL.

**`docker stop` does not deregister instances from external load balancers.** Drain upstream proxies beforehand or wire container lifecycle/service discovery hooks.

### 13.1. Exec-Form `ENTRYPOINT`

Minimal Dockerfile for an executable Spring Boot JAR:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY orders-app.jar /app/app.jar

EXPOSE 8080

STOPSIGNAL SIGTERM

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Illustrative example omitting pinned digests, non-root users, and production security controls. Production images require pinned bases, strict ownership, protected secrets, health probes, and verified artifact checksums.

### 13.2. Why Is Shell-Form `ENTRYPOINT` Risky?

Never assume shell-form:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

forwards signals and manages processes like exec-form. A shell at PID 1 may swallow SIGTERM instead of forwarding it to the child JVM.

When a bootstrap script is needed, end with **`exec java ...`** or run a tested init/supervisor that forwards signals and reaps children.

### 13.3. Docker Compose

Compose services configure stop signals and timeouts via:

~~~yaml
services:
  orders:
    image: example/orders:approved-staging
    stop_signal: SIGTERM
    stop_grace_period: 90s
    ports:
      - "8080:8080"
~~~

Demo config only. Even with `stop_grace_period`, external LBs/service discovery still need separate traffic draining.

### 13.4. PID 1 Does Not Replace Application Graceful Shutdown

Making Java PID 1 delivers signals cleanly to the JVM; without shutdown hooks/lifecycle cleanup or timely traffic refusal, business requests still break.

**Signal delivery** and **application-level draining** are two independent requirements.

## 14. Kubernetes Pod Termination: Real Phases

When a running Pod receives a termination request, Kubernetes runs a time-bounded termination sequence:

~~~mermaid
sequenceDiagram
    participant Op as Controller/Operator
    participant API as Kubernetes API
    participant Kubelet as Kubelet
    participant EP as EndpointSlice/Ingress
    participant Pod as Pod/Tomcat

    Op->>API: Delete Pod / rollout
    API->>API: Mark terminating + grace deadline
    API-->>EP: Endpoint state updates
    API-->>Kubelet: Termination observed
    Kubelet->>Pod: Run preStop hook if configured
    Note over Pod: Hook consumes grace budget
    Kubelet->>Pod: Send termination signal
    Pod->>Pod: Shutdown lifecycle + cleanup
    Note over Kubelet,Pod: Force kill may occur on deadline expiry
~~~

This illustrates **component interactions**, not a strict synchronous timeline between EndpointSlice propagation and lifecycle hooks across every cluster/controller. Control plane, data plane, and kubelet act asynchronously.

### 14.1. EndpointSlice Terminating/Ready Conditions

In modern Kubernetes, terminating Pod endpoints are marked unready for normal traffic via EndpointSlice terminating/serving conditions.

Still, proxies with stale state or persistent connections can keep hitting the Pod. Never assume Pod deletion instantaneously stops all traffic.

### 14.2. `preStop` Runs Before the Termination Signal

If a `preStop` hook is defined, kubelet runs it before sending TERM to the process. Hook duration **counts against the shared termination grace budget** rather than extending it.

A slow or hung `preStop` hook steals shutdown time from the JVM.

### 14.3. SIGTERM and Container Processes

After `preStop` (if present), kubelet/runtime sends the termination signal. If an entrypoint wrapper swallows the signal, the JVM sits idle until the grace period ends and force-kill strikes.

Inspect image `ENTRYPOINT`, PID 1, init processes, and workload behavior directly.

### 14.4. Grace Period Expiry

If the process still has not exited, the runtime force-kills the container. Therefore bound all application cleanup with timeouts and design crash recovery for interrupted jobs.

## 15. Example Kubernetes Deployment with Readiness and Termination Grace

Example for a Java/Tomcat app exposing a real readiness endpoint at **`/orders/internal/ready`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: orders
          image: example/orders:approved-staging
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /orders/internal/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
~~~

**Instructional template only**, not production-ready: add resource requests/limits, `securityContext`, image digests, liveness/startup probes, Service/Ingress, secrets, and operational policies.

### 15.1. Why Use `preStop sleep`?

A short pause before SIGTERM lets endpoint/routing updates reach proxies before the JVM starts shutting down.

It is only a **time-based mitigation**, not proof that draining finished. Pair it with signaling/observability to verify incoming requests actually stopped.

### 15.2. The Image Must Contain Commands Invoked by `preStop`

The snippet calls `/bin/sh` and `sleep`. On distroless/minimal images, those binaries are absent and the hook fails.

Match your hook mechanism to the actual image instead of blindly copying shell snippets.

### 15.3. How to Choose 90 Seconds?

Never copy `90` blindly. Measure:

~~~text
T_endpoint propagation
T_longest legitimate HTTP request
T_app graceful stop
T_background cleanup
T_operational safety margin
~~~

With a 45-second Spring Boot graceful phase and a 10-second `preStop`, ensure all remaining shutdown phases and safety margin still fit inside Kubernetes's grace budget.

### 15.4. Readiness Should Fail Before Liveness Does

When `/orders/internal/ready` sees draining state, returning 503 early signals "stop routing new requests". Keep `/live` passing during drain to avoid triggering restarts.

## 16. What Should and Shouldn't `preStop` Do?

Three common design patterns:

### 16.1. Pattern A: Wait for Propagation Only

~~~text
Pod marked terminating
    -> short preStop sleep
    -> SIGTERM
    -> Spring Boot/Tomcat graceful shutdown
~~~

Simple to configure, though it cannot verify whether the LB actually finished draining. Measure real incoming request arrival rates.

### 16.2. Pattern B: Call a Trusted Control Endpoint to Initiate Drain

~~~text
preStop:
    -> call authenticated/restricted local drain control
    -> readiness flips NOT_READY
    -> wait for propagation + current in-flight
    -> exit hook
    -> SIGTERM
~~~

Works well with app drain flags and in-flight counters. **Never leave the control endpoint public or unauthenticated**, and test how it behaves if the endpoint errors or times out.

### 16.3. Pattern C: App Handles Shutdown Upon Receiving TERM

~~~text
SIGTERM
    -> application enters refusing-traffic
    -> embedded web server graceful phase
    -> close resources
    -> JVM exit
~~~

Sufficient in topologies where endpoint removal and signal delivery coordinate tightly. If ingress propagation lags, stray new requests may still hit the stopping node.

### 16.4. Never Write a Hook That Can Hang Indefinitely

A `preStop` script looping until `in-flight == 0` while a WebSocket stays open eats the entire grace budget. Add deadlines, cancellation, logging, and clear timeout policies.

### 16.5. Never Label `preStop sleep` as "Zero Downtime"

A fixed sleep is just one piece of the protocol. Claiming zero or minimal disruption requires fault-injection evidence, request success rates, business correctness checks, and live proxy metrics.

## 17. Rolling Deployments, PDBs, and Surviving Capacity

Suppose a cluster runs three Tomcat replicas, each handling ~30% capacity. When one drains, traffic shifts onto the remaining two.

If those two lack headroom, **the shutdown process itself causes 5xx errors** even while old requests on the draining node finish cleanly.

### 17.1. Deployment Rolling Update Strategy

Illustrative strategy:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
~~~

When zero unavailable replicas are permitted during rollouts, ensure cluster capacity allows creating an extra Pod and readiness probes accurately guard traffic. Exact settings depend on quotas, scheduling rules, and availability policies.

### 17.2. PodDisruptionBudget

A PDB limits **certain voluntary disruptions** via supported eviction mechanisms. It does not guard against node crashes, direct Pod deletions, or every Deployment rollout scenario as often assumed.

Nor does a PDB **guarantee** surviving nodes hold enough DB pool/CPU/connection capacity to absorb shifted load.

### 17.3. Scale-In Differs from Rolling Updates

During scale-in, total capacity shrinks permanently after Pods terminate. Before scaling in:

- Confirm adequate remaining headroom.
- Assess session affinity and user redistribution.
- Check total DB connections across surviving nodes.
- Confirm post-scale-in traffic meets SLOs.
- Avoid scaling down many nodes simultaneously during spikes.

### 17.4. Rolling Updates With Stateful Sessions

If sessions reside solely in one JVM with sticky LB routing, draining drops user sessions when the node stops. Graceful request draining does not automatically migrate `HttpSession` state to surviving nodes.

Use session replication/shared stores when needed, or set UX/re-login policies. Never equate "request draining" with "migrating every `HttpSession`".

## 18. Reverse Proxies, Load Balancers, and Upstream Draining

Infrastructure may use NGINX, HAProxy, Envoy, cloud LBs, Ingresses, or service meshes—each with distinct health checks, connection draining, slow-start, and timeout mechanics.

### 18.1. Where Does Draining Happen?

In a multi-tier path:

~~~text
Browser -> CDN -> Edge LB -> Ingress -> Service -> Tomcat
~~~

Removing a node at one tier may not immediately update upstream caches or routers. Identify which component actually **selects backend targets** for incoming requests.

### 18.2. Connection Draining Differs from Request Draining

Proxies pool TCP connections to backends for throughput. On backend deregistration, a proxy may:

- Stop opening new TCP connections.
- Allow active requests to finish.
- Stop reusing idle pooled connections.
- Force-close sockets after an idle/grace timeout.
- Handle HTTP/2 and WebSockets differently.

Verify exact proxy version/protocol behavior rather than guessing from a config flag named "drain" that requests wait indefinitely.

### 18.3. Sticky Routing and JSESSIONID

With Tomcat `jvmRoute` and LB session affinity, sessions pin to the draining node. Once it leaves the pool:

- The LB must fail over to a healthy node per policy.
- Replicated/shared session stores must hold the state for seamless continuity.
- Route cookies may update per proxy mechanism.
- Without session HA, affected users are logged out.

Graceful shutdown never fixes missing session state design.

### 18.4. Align Timeouts Along the Request Path

If the proxy times out at 20s while Tomcat lets requests run 60s, clients get 504s even though Tomcat succeeds. Enforce consistent timeout contracts end to end.

Never set proxy timeouts to infinity just to hide slow queries or hung requests.

## 19. HttpSession and Stateful Data During Node Termination

While draining, active sessions continue serving and mutating during final requests.

### 19.1. Local Sessions

With local session managers, stopping the JVM loses sessions unless configured persistence restores them—and local disk persistence does not automatically recover sessions on a different node.

For true failover, pick an explicit strategy:

- Tomcat clustering/session replication.
- External session store.
- Stateless token-based flows.
- Accepting user re-login per policy.

### 19.2. Session Replication Does Not Guarantee Zero Loss

With asynchronous session deltas, stopping before peers receive final changes drops recent updates. Account for replication latency, shutdown ordering, and restore behavior when planning drains.

For orders/payments, critical business state belongs in durable transactional storage with idempotency, never solely in `HttpSession`.

### 19.3. Session Expiry During Draining

A session expiring mid-drain should not crash in-flight requests. Verify session handling in filters, controllers, async callbacks, and expiry policies.

### 19.4. Never Wait for Zero Active Sessions

With sticky routing, waiting until a node hits 0 active `HttpSession`s can take hours. Never gate shutdown solely on "zero sessions"; size drain criteria around active requests and documented session SLAs.

## 20. WebSockets, SSE, and Long Polling

Long-lived channels cannot be drained like brief GET requests.

### 20.1. WebSockets

When a node stops:

- Open WebSocket TCP connections will close.
- The app should send clean close frames while time remains.
- Clients must reconnect to healthy nodes.
- Auth/session state may need re-validation.
- Subscription state/cursors must persist or restore on reconnect.

**`HttpSession` replication never migrates an open WebSocket TCP socket across JVMs.**

### 20.2. Server-Sent Events

SSE holds HTTP responses open indefinitely. Waiting for every SSE stream to finish naturally exceeds shutdown deadlines. Close streams cleanly with an event/control signal so clients reconnect and resume via `Last-Event-ID`/cursors.

### 20.3. Long Polling

If clients hold 30–60s polling requests, decide whether to let current polls finish or terminate them early cleanly—factoring that directly into the drain budget.

### 20.4. Draining Policies by Protocol Type

| Protocol/work | Drain policy |
|---|---|
| Short HTTP GET/POST | Stop new routing; wait for completion |
| Servlet async | Track through `onComplete`/`onTimeout`/`onError` |
| WebSocket | Close/reconnect/resubscribe |
| SSE | End stream cleanly and resume via cursor |
| Long polling | Stop new polls; terminate within deadline |
| Large file uploads | Enforce timeouts and resumable upload protocols |
| Background batch | Checkpoint/ack/requeue or bounded completion |

## 21. Background Tasks, Schedulers, and Queue Consumers

Beyond Servlet requests, Tomcat apps often run:

- `@Scheduled` jobs.
- `ExecutorService` thread pools.
- JMS/Kafka/RabbitMQ consumers.
- Database polling workers.
- Outbox processors.
- Email/notification senders.
- Cache refreshers.
- File processing jobs.

Halting HTTP traffic does not halt these background intakes.

### 21.1. Two Forms of Intake

**HTTP intake:** new requests from LB/ingress.

**Background intake:** broker deliveries, scheduler triggers, or queue leases.

Clean draining must **pause new work at both intakes** when an instance prepares to stop.

### 21.2. Coordinated Shutdown Flow

~~~text
1. Mark HTTP NOT_READY / deregister from LB
2. Pause queue consumers and stop scheduling new jobs
3. Complete or checkpoint in-flight work
4. Commit/ack only after durable outcome
5. Flush telemetry if feasible
6. Stop application/context and close pools
7. JVM exit
~~~

For unacknowledged broker messages, define **retry/requeue** behavior per broker semantics and idempotent consumers.

### 21.3. Never Acknowledge Before Durable Commit

Acking a broker message before committing the DB leaves lost work if killed mid-step. Committing the DB before acking risks redelivery and duplicate work.

Shutdown mechanics never cure this alone; use transactions/outbox patterns, idempotency, and reconciliation.

### 21.4. Shutdown Hooks and Race Conditions

Closing an `ExecutorService` while active requests still submit tasks throws `RejectedExecutionException`. Follow strict order:

- Stop accepting new intake.
- Wait for legitimate in-flight submissions to finish.
- Call executor `shutdown()`.
- `awaitTermination` with bounded timeout.
- Cancel/interrupt if permitted by policy.
- Close downstream resources only after tasks stop using them.

## 22. JNDI DataSource, Transactions, and Cleanup Order

Tomcat apps frequently borrow DB connections from a JNDI `DataSource`. During stop:

- Stop accepting new DB-using requests.
- Let active transactions commit or roll back cleanly.
- Ensure connections return to the pool.
- Stop background DB-using consumers.
- Close the pool at Context/Service shutdown per lifecycle ownership.

### 22.1. Try-With-Resources Per Request

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import javax.sql.DataSource;

public final class OrderQuery {
    private final DataSource dataSource;

    public OrderQuery(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long orderId) throws Exception {
        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

Illustrates resource management only, not full transaction policy. Closing a `Connection` in `try`-with-resources **returns it to the pool** when backed by a pooling DataSource.

### 22.2. Never Close Pools Too Early

Closing the pool while requests or background tasks still run triggers `SQLException` and failed transactions mid-grace-period.

Respect framework/container ownership for pool teardown; custom hooks must never manually close a Tomcat Context-managed pool without knowing lifecycle order.

### 22.3. Hung Transactions Cannot Block Shutdown Forever

Set query/transaction timeouts and watch DB lock waits. If transactions miss the budget, enforce safe rollback/cancellation and recovery.

Align JDBC pool timeouts with HTTP proxy timeouts across the stack.

## 23. Logging, Metrics, and Verifying Shutdown Completion

Trace rollouts with an observable timeline:

~~~text
T0  drain requested (node=orders-b, reason=rollout)
T1  readiness=false / LB backend disabled
T2  last new request accepted (observed)
T3  in_flight_http=0, async=0
T4  consumers paused, active_jobs=0
T5  SIGTERM observed / Spring/Tomcat shutdown begins
T6  data sources/executors closed
T7  JVM exited
T8  replacement node ready; traffic healthy
~~~

Exact times and order vary; record real observed timestamps rather than inferring T2 from T1.

### 23.1. Metrics to Track

| Category | Metrics / observations |
|---|---|
| Traffic | Per-node request arrivals, RPS, 5xx/502/503/504 |
| In-flight | Active sync/async requests, max request age |
| Sessions | Created/active/expired, failover continuity |
| Connections | Active keep-alive/HTTP2/WebSocket/SSE counts |
| Workers | Active jobs, consumer state, unacked messages |
| Tomcat | Connector threads, Context lifecycle, exceptions |
| JVM | Heap/GC, thread count, process exit code |
| JNDI/DB | Borrowed/idle/waiting pool counts, open transactions |
| LB/Service | Draining/healthy backend state, routing shifts |
| Deployment | Pod UID, image digest, release ID, drain reason |

Exact metric names depend on Tomcat, Micrometer/Actuator, JMX, ingress, and instrumentation; never assume an `in_flight_http` metric exists by default everywhere.

### 23.2. Exclude Session Credentials from Logs

Never log `JSESSIONID`, Authorization headers, passwords, or tokens during shutdown debugging. Log sanitized correlation/request IDs, routes, node labels, statuses, and business transaction IDs.

### 23.3. Never Look at Exit Code Alone

Exit code 0 can still accompany 5xx spikes or lost transactions. Judge success by **user-visible outcomes, clean resource teardown, and surviving cluster capacity**.

## 24. systemd: Stopping Java Services by Lifecycle

On Linux VMs, Tomcat may run under systemd rather than Kubernetes.

Example **service unit for a Spring Boot executable JAR** (not standalone Tomcat):

~~~ini
[Unit]
Description=Orders Spring Boot service
After=network.target

[Service]
Type=simple
User=orders
WorkingDirectory=/opt/orders
ExecStart=/usr/bin/java -jar /opt/orders/orders.jar
KillSignal=SIGTERM
TimeoutStopSec=90s
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

**`90s` is illustrative**; size it from drain times, request latency, framework shutdown, and JVM cleanup. Adjust Java paths, users, and artifacts to match your host.

### 24.1. `systemctl stop` Does Not Notify Load Balancers

On an authorized staging VM:

~~~bash
sudo systemctl stop orders.service
~~~

triggers systemd to send the termination signal. However, it **does not deregister** the host from cloud LBs, reverse proxies, or DNS/service discovery without external automation.

Production procedures must **drain the backend first** via LB tooling/automation, confirm incoming traffic dropped, and only then stop the service.

### 24.2. `TimeoutStopSec` Must Align with App Policies

If systemd kills at 30s while Spring Boot graceful shutdown waits up to 45s, the outer timeout cuts off cleanup prematurely.

Before tweaking timeouts blindly, measure:

- Request completion times.
- Cleanup duration.
- Remaining background jobs.
- When the backend left LB routing.
- When the process actually exited.

### 24.3. Avoid Misconfigured `ExecStop` Scripts

An `ExecStop` script that fires an async command and returns immediately causes systemd to proceed killing remaining processes unexpectedly.

Any `ExecStop` must **wait for real shutdown completion**; with foreground Java apps handling SIGTERM properly, letting systemd send SIGTERM directly is cleaner.

### 24.4. Restart Policies and Exit Codes

Align `Restart=on-failure` with expected stop exit codes. Wrappers and signal handlers affect exit codes; never treat every non-zero exit blindly as a Tomcat crash. Verify `systemd` journal, `MainPID`, and exit status in staging.

## 25. Windows Services and Tomcat Service Wrappers

On Windows, Tomcat runs via Apache Commons Daemon/Procrun or another Windows Service manager.

### 25.1. Differences from Unix

Windows Service Control Manager sends service control messages rather than Unix `SIGTERM`. Stop commands trigger wrapper shutdown logic, invoking Tomcat's shutdown lifecycle.

Never apply Linux `kill -TERM` instructions on Windows, and never treat `taskkill /F` as graceful.

### 25.2. The Order Remains Identical

~~~text
1. Disable/remove backend from LB
2. Wait for routing propagation
3. Wait for in-flight requests/jobs within deadline
4. Issue Service Stop via Windows SCM/wrapper
5. Wait for service STOPPED
6. Verify pools/ports released and cluster traffic healthy
~~~

### 25.3. Stop Timeouts and Wrapper Config

Windows SCM and wrappers enforce their own timeouts. If the wrapper force-kills sooner than app cleanup requires, upstream draining alone cannot guarantee clean shutdown. Tune per your wrapper version's docs and test live.

### 25.4. Never Kill a Service-Managed Process Directly

Stop service-managed Tomcat strictly through its service control path after draining. Killing the process directly can trigger immediate manager restarts or skip stop hooks.

## 26. Multi-Container Pods, Sidecars, and Service Meshes

A Pod may contain:

~~~text
Pod orders:
  - Tomcat application container
  - Service mesh proxy sidecar
  - Telemetry sidecar (if present)
~~~

If the proxy sidecar exits **before** Tomcat finishes active requests, connections or telemetry break while Tomcat is still running.

### 26.1. Intentional Shutdown Ordering

Determine:

- Which components still need networking during Tomcat cleanup.
- Whether the proxy refuses new traffic while forwarding existing in-flight requests.
- Whether sidecars run independent shutdown timers.
- Whether telemetry exporters have time to flush events.
- How your Kubernetes version supports native sidecar lifecycles.

Never assume multi-container Pods terminate in identical order across differing specs.

### 26.2. Service Mesh and mTLS

Tomcat may receive plain HTTP from a sidecar while external clients use HTTPS/mTLS through the mesh. Measure connection lifecycles across **both sidecar and Tomcat** during drains, not just Tomcat sockets.

### 26.3. `preStop` Across Multiple Containers

With independent hooks on app and sidecar containers, never assume one hook finishes before another without explicit coordination. Test real cluster timings, especially under streaming traffic.

## 27. Runbook: Draining One Instance in a Load-Balanced Cluster

Suppose staging runs three Tomcat instances behind an ops-managed LB.

### 27.1. Pre-Checks

1. Confirm operator authorization and test/maintenance window.
2. Identify node ID, release version, Context path, and routing group.
3. Verify all remaining nodes are healthy.
4. Verify N-1 capacity headroom before pulling a node.
5. Verify dashboards show arrivals/in-flight/5xx/business success.
6. Confirm rollback/re-enable procedures for the backend.
7. Account for sticky sessions and session stores/replication.
8. Identify long-lived connections and background jobs needing teardown.

### 27.2. Drain and Stop

~~~text
Phase A — Stop new work:
  A1. Set node DRAINING / readiness false.
  A2. LB deregister/disable node for new requests.
  A3. Verify actual new-request arrivals decline.

Phase B — Finish active work:
  B1. Wait bounded time for in-flight HTTP/async tasks.
  B2. Close/reconnect WebSocket/SSE if required.
  B3. Pause queue consumers, checkpoint/ack jobs safely.
  B4. Verify business state and pool activity.

Phase C — Terminate:
  C1. Send graceful stop/SIGTERM via owning runtime.
  C2. Await bounded JVM/Tomcat cleanup.
  C3. Verify process/container/service exit.
  C4. Escalate only on timeout according to incident policy.

Phase D — Verify:
  D1. Observe remaining nodes and service SLO.
  D2. Verify no abnormal 5xx/retries/duplicate writes.
  D3. Capture logs/timeline and deployment result.
~~~

### 27.3. What If Traffic Doesn't Drop After Deregistration?

Never proceed with killing the process merely because the LB UI says disabled. Check:

- Which proxy still sends requests?
- Are service discovery/EndpointSlice updates lagging?
- Are direct-to-node clients bypassing the LB?
- Are HTTP keep-alive/HTTP2 connections still reusing sockets?
- Are DNS caches or sidecar routes stale?
- Is the health check hitting the wrong Context?
- Does the drain timeout policy need adjusting?

If critical requests keep arriving, wait within budget or abort rollout rather than extending deadlines infinitely.

### 27.4. What If Background Tasks Don't Finish?

Inspect job type and restartability:

- Can the task resume from a checkpoint?
- Does the job carry an idempotency key?
- Was the broker message already acked?
- Did the transaction already commit?
- Can it cancel cleanly without corrupting state?
- Should it wait longer within an approved budget?

If unable to finish, record state explicitly and run recovery policies—never mark it a clean shutdown.

## 28. Runbook: Rolling Update of a Kubernetes Deployment

Kubernetes automates Pod lifecycles, yet operators still verify app and traffic behavior.

### 28.1. Preflight

- Deployment replicas and `maxUnavailable`/`maxSurge`.
- Pod `terminationGracePeriodSeconds`.
- Confirm `preStop` commands actually exist inside the image.
- App readiness/liveness/startup probes.
- Tested Spring Boot/Tomcat graceful behavior.
- Service/EndpointSlice/Ingress/mesh routing.
- PDB/eviction policy and node capacity.
- Sticky sessions and state stores.
- Baseline error rates and latencies.

### 28.2. Example Rollout Command

Authorized staging namespace only:

~~~bash
kubectl rollout restart deployment/orders -n staging
~~~

This triggers a rollout per Deployment strategy; **it does not automatically validate business workflows or stop failing requests**. Monitor Pod events, readiness, metrics, and progress.

### 28.3. Observing the Rollout

Read-only inspection commands:

~~~bash
kubectl rollout status deployment/orders -n staging
kubectl get pods -n staging -l app=orders
kubectl get endpointslices -n staging
~~~

A namespace may hold many EndpointSlices; filter by Service labels during operations. Never treat `Terminating` Pod phase as proof that all ingresses stopped routing.

### 28.4. Abort and Rollback

If error rates or readiness regress past gates, halt/roll back per organizational deploy processes. Rolling back binaries never reverses incompatible DB schema or data changes.

### 28.5. Rollout Completion Checks

- Image digests and app versions match cluster-wide.
- New requests route evenly across healthy replicas.
- All old Pods exited within `terminationGracePeriodSeconds`.
- Zero sustained 5xx/session failures.
- Zero abnormal unacked jobs or duplicate transactions.
- Tomcat/JNDI/DB pools stable post-rollout.

## 29. Fault-Injection Testing to Prove Ordered Termination

YAML and runbooks on paper are not enough; measure under controlled staging tests.

### 29.1. Suggested Workload

Generate three synthetic request profiles:

1. **Fast GET:** completes in tens of milliseconds.
2. **Valid slow GET/POST:** bounded artificial delay without holding DB locks needlessly.
3. **Idempotent POST:** writes a synthetic transaction and returns response.

Add WebSocket or SSE clients if your app uses long-lived channels.

### 29.2. Before Drain

- Start a bounded, rate-capped load generator.
- Confirm baseline RPS/latency and business success.
- Record node IDs serving each request.
- Record per-node in-flight counts.
- Tag every synthetic POST with a unique transaction ID.

### 29.3. During Drain

1. Transition one node to `DRAINING`.
2. Watch LB backend lists and readiness.
3. Record **request start timestamps** arriving after the drain marker.
4. Confirm in-flight requests started before the marker complete cleanly.
5. Watch WebSocket/SSE reconnects and background jobs.
6. Send SIGTERM/stop once criteria pass or deadline arrives.
7. Record the exact process exit timestamp.

### 29.4. After Drain

- New requests keep succeeding on surviving nodes.
- Synthetic POSTs yield zero duplicate records beyond contract.
- Zero sustained 502/503/504 errors.
- Zero leaked connections/jobs.
- Unfinished tasks requeue/recover cleanly.
- Shutdown duration stays inside budget.

### 29.5. Separate Graceful Tests from Crash Tests

Run a **separate** controlled kill/crash test to measure resilience without drain time. Never present crash fault-injection results as proof that graceful shutdown works.

## 30. Testing Timeouts and Boundary Conditions

Edge cases to simulate:

| Scenario | What to observe |
|---|---|
| Request arrives right as readiness flips false | Does the LB still route it? |
| Reused keep-alive connection sends new request | How do proxy/Connector handle it? |
| Multiplexed HTTP/2 connection active | Are existing and new streams cleanly handled? |
| Request exceeds grace period | Timeout/cancel/recovery behavior |
| Async request still pending | Do metrics and shutdown track it? |
| DB transaction waiting on lock | Cleanly aborted or rolled back? |
| Queue consumer received message unacked | Requeued/deduplicated cleanly? |
| Long-lived WebSocket | Close/reconnect/resubscribe |
| SIGTERM fails to reach JVM | Force-killed after timeout? |
| `preStop` hook hangs | How much grace time consumed? |
| Ingress/controller propagation lags | Do new requests keep hitting node? |
| Surviving node saturates | p95/5xx post scale-in |
| Readiness fails while liveness passes | Does Pod stay alive to finish draining? |
| App finishes yet sidecar stops first | Network/telemetry failures |
| Multi-version rolling deployment | Session/data compatibility |
| Pod deleted on total node loss | Crash recovery vs. graceful path |

### 30.1. Never Test at Zero Traffic

A clean shutdown at 0 RPS proves nothing about active request handling. Ensure at least one slow request is mid-flight when draining starts.

### 30.2. Audit Deadlines Across All Layers

An LB timeout of 30s, Tomcat timeout of 60s, app grace of 45s, and Kubernetes grace of 50s conflict across layers. Map them on one timeline against real request/job durations and align consistently.

### 30.3. Do Not Optimize Solely for Fast Pod Exit

A Pod exiting in 1 second looks snappy on deployment graphs while dropping active requests. The goal is **service quality through clean draining**, not minimizing termination seconds.

## 31. Common Anti-Patterns That Break Graceful Shutdown

### 31.1. Sending SIGKILL Immediately on Deploy

Forced termination skips JVM shutdown hooks and clean lifecycles. Apps still need crash recovery for unexpected kills, yet never choose crashing as routine shutdown.

### 31.2. Calling `systemctl stop` Without Deregistering LB

Routing new requests into a closing Connector triggers errors. Integrate LB/control-plane draining or runbooks beforehand.

### 31.3. Flipping Readiness Then Immediately Killing the Process

Readiness updates need propagation time. Immediate kills break proxies still holding old upstreams or active requests.

### 31.4. Failing Liveness to Force Node Replacement

Liveness failure triggers crash-restart policies instead of planned draining. Reserve readiness for "refuse new requests" and liveness for "process needs restarting".

### 31.5. Making `preStop sleep` Nearly Equal the Grace Period

If `preStop` burns almost the whole budget, SIGTERM leaves the JVM zero time to finish requests and clean up.

### 31.6. Shell Wrapper Swallowing SIGTERM

The container appears asked to stop, yet the JVM never hears SIGTERM and gets force-killed at timeout, bypassing all shutdown hooks.

### 31.7. Waiting for Active Sessions to Reach Zero

`HttpSession`s can linger idle for tens of minutes. Waiting for all sessions to expire blocks scale-in indefinitely. Base drain completion on **active work**, not idle session counts.

### 31.8. Counting Active Threads Instead of In-Flight Requests

Servlet async, HTTP/2, and WebSockets decouple request lifecycles from platform worker threads. Use protocol-accurate instrumentation.

### 31.9. Closing the JNDI Pool Before Transactions Finish

In-flight DB requests throw errors if pools close prematurely. Always stop intake, wait/roll back active work, then close pools once consumers finish.

### 31.10. Blindly Retrying Every POST on 502

A DB transaction may have committed before the response vanished. Non-idempotent retries duplicate orders/payments. Enforce idempotency keys, transaction IDs, and reconciliation.

### 31.11. Stopping Many Pods Simultaneously Without Checking Capacity

Even with per-Pod graceful shutdown, insufficient capacity on survivors spikes 503s and p99. Respect availability/capacity budgets on scale-in and rollouts.

### 31.12. Ignoring Service Mesh/Sidecar Shutdown Ordering

Apps fail to flush network calls if sidecars stop early, or proxies push requests into closed apps. Test real multi-container termination order.

### 31.13. Missing Finite Deadlines

Blocked DB locks or endless WebSockets can hang termination forever. Graceful paths require **bounded waits** and timeout recovery.

### 31.14. Assuming "Exit Code 0" Equals Zero Downtime

Exit codes reveal nothing about client errors, retries, duplicate transactions, lost sessions, or upstream saturation. Verify user-facing quality gates externally.

## 32. Shutdown Troubleshooting Table

| Symptom | Possible cause | Evidence to inspect | Fix |
|---|---|---|---|
| 502/503 spikes during Pod termination | LB didn't drain / Connector stopped early | Request start times, EndpointSlice, proxy logs | Drain earlier, add propagation budget |
| SIGTERM logged yet JVM won't exit | Hung hook/task, non-daemon background threads | Thread dumps, process tree, logs | Add timeouts/cancellation and cleanup |
| JVM never logs SIGTERM | PID 1 wrapper dropped signal | Container process tree, `ENTRYPOINT` | Use exec-form or signal-forwarding init |
| `preStop` finishes yet requests get cut | Insufficient remaining grace period | Hook/SIGTERM/kill timeline | Trim hook sleep or justify larger grace budget |
| Pod stays up until grace expires, then KILL | Active requests, WebSockets, hung hooks | Active work metrics, termination timestamps | Bounded drains and recovery paths |
| Liveness restarts Pod mid-drain | Probe misused for drain | Probe events, readiness/liveness status | Separate probe semantics |
| `Readiness=false` yet RPS remains positive | Stale proxy, keep-alive/direct clients | Upstream logs, routing/HTTP2 connections | Coordinate LB/proxy draining |
| Sessions lost across updates | Local non-HA sessions | Session manager, sticky config, cookies | Shared store/replication or re-login policy |
| WebSockets disconnect | Open sockets cannot migrate | Close codes, reconnect metrics | Client reconnect/resubscribe |
| Checkout creates duplicate rows | Retry after lost response | Idempotency keys, DB records | Durable deduplication/reconciliation |
| JDBC errors during shutdown | Pool closed before active tasks | Pool lifecycle + stack traces | Fix teardown ordering |
| Queue jobs dropped | Acked before durable commit | Broker offsets/acks, DB commits | Checkpoint/requeue/idempotency |
| Consumers double-process after restart | Committed before acking | Transaction IDs, broker redelivery | Idempotent consumers |
| p95 spikes during scale-in | Insufficient surviving capacity | Per-node RPS, CPU/JDBC waits | Tune replica/capacity budgets |
| Tomcat Connector stopped while LB keeps routing | Missing deregistration integration | LB config, health logs | Decouple routing drain before stop |
| Windows Service refuses to stop | Wrapper stop timeout or hung hook | SCM logs, Procrun config | Review wrapper lifecycle |
| systemd immediately restarts stopped service | Restart policy/exit code/external trigger | Journal, unit config, orchestrator | Fix control path |
| Sidecar closes before app | Wrong container lifecycle order | Sidecar logs, network errors | Coordinate termination order |
| Readiness passes while `/orders` fails | Probe hits wrong target | Context state, app routes | Target actual app endpoint |
| "Clean" shutdown yet high p99 | Proxy holds connections or DB lock waits | Tracing, timeouts, DB wait metrics | Tune drain and fix DB bottlenecks |

### 32.1. Diagnose in Layer Order

1. **Control plane:** did Deployment/Service/EndpointSlice/LB shift routes?
2. **Network:** are proxy keep-alive and HTTP/2 sockets lingering?
3. **Tomcat:** request start/completion, Connector lifecycle, Contexts.
4. **Application:** do async/WebSocket/background jobs honor deadlines?
5. **Data:** JDBC transactions, broker acks, idempotency state.
6. **Supervisor:** did the JVM get the signal and exit before grace expiry?
7. **User experience:** did 5xx, retries, or duplicate/cancelled transactions rise?

Never tweak Kubernetes `terminationGracePeriodSeconds` before knowing whether the bottleneck sits in propagation or application teardown.

## 33. Choosing a Shutdown Strategy by Environment

| Environment | Traffic control | Stop signal | Outer deadline | Common pitfall |
|---|---|---|---|---|
| External Tomcat behind LB | Disable/deregister backend | Catalina/service stop | Supervisor/LB policy | Assuming shutdown port drains LB |
| Bare embedded Tomcat | App readiness + LB | JVM/app stop | Service manager/container | Missing graceful lifecycle orchestration |
| Spring Boot embedded | Readiness, proxy | SIGTERM → Boot lifecycle | Kubernetes/Docker/systemd | Assuming `server.shutdown` handles endpoint propagation |
| Standalone Docker | External LB/service discovery | `docker stop` / container signal | Docker stop timeout | PID 1 missing SIGTERM |
| Docker Compose | Proxy/LB config or app endpoint | `stop_signal` | `stop_grace_period` | Lacking a real readiness control plane |
| Kubernetes | Pod EndpointSlice/Service/Ingress | `preStop` + TERM | `terminationGracePeriodSeconds` | Hook eating full budget; stale connections |
| systemd VM | Drain LB before `systemctl stop` | systemd SIGTERM | `TimeoutStopSec` | Stopping before LB finishes draining |
| Windows Service | Drain LB before SCM Stop | Service Stop control | Wrapper/SCM timeout | Mismatched wrapper lifecycle |

### 33.1. Three Criteria Shaping Your Strategy

- **Is routing controlled?** Without LB deregistration, implement strict app-level refusal/retry contracts.
- **Are active tasks finite in duration?** If not, split into async checkpoints/reconnects.
- **Can business state recover from sudden crashes?** If not, graceful shutdown alone cannot protect data integrity.

### 33.2. When Only One Tomcat Instance Exists

With a single node and no standby, draining traffic leaves users without any backend—zero downtime is not achievable.

Zero-downtime maintenance requires at least one standby/replacement instance or failover architecture. Otherwise, schedule a maintenance window rather than claiming graceful shutdown delivers zero downtime.

## 34. Lab Exercise A — Testing Drain Across Three Tomcat Nodes

**Lab strictly for an isolated, authorized staging environment.**

### 34.1. Scenario

~~~text
LB
  |- node A (READY)
  |- node B (READY)
  |- node C (READY)

GET /orders/api/catalog: fast
POST /orders/api/checkout: idempotent, writes synthetic DB row
GET /orders/api/report: bounded slow request
~~~

Note: endpoint paths are examples only, not built-in Tomcat endpoints.

### 34.2. Preparation

1. Deploy the compatible app across all three nodes.
2. Include node labels in structured logs/internal test response headers.
3. Enable per-node traffic metrics and request IDs.
4. Create synthetic datasets and test accounts.
5. Generate steady, rate-capped background load.
6. Confirm baseline p95/5xx and capacity headroom.
7. Verify how to re-enable/roll back node B.

### 34.3. Execution

1. Start a valid slow report request on node B.
2. Mark node B `DRAINING`, flipping readiness ineligible for new requests.
3. Disable node B in the LB and record the timestamp.
4. Continue sending new requests through the public LB.
5. Confirm new requests shift onto A/C after the propagation window.
6. Confirm the in-flight report request on B finishes cleanly.
7. Once B holds zero critical in-flight requests, issue graceful stop to B.
8. Confirm B exits cleanly within the grace budget.
9. Monitor 5xx/p95 and business correctness on A/C.
10. Restart B, wait for readiness to pass, and rejoin the pool.

### 34.4. Record Results

| Metric | Data to collect |
|---|---|
| `T_begin_drain` | Exact timestamp |
| `T_last_new_request_B` | Last request arriving on B before/after marker |
| `T_last_inflight_complete` | When the last pre-drain request finished |
| `T_SIGTERM` | When the JVM received the signal |
| `T_JVM_exit` | When the JVM stopped |
| HTTP errors | 502/503/504 rate per phase |
| Business correctness | Succeeded transaction IDs with zero duplicates |
| Remaining capacity | CPU/JDBC/p95 on A and C |
| Session continuity | Whether any users lost sessions |

### 34.5. PASS/FAIL

PASS when SLO gates hold, zero out-of-contract business errors occur, traffic stops hitting B after the propagation window, and B stops within budget.

FAIL or INCONCLUSIVE if incoming request timings weren't captured, load was insufficient, sessions vanished unexpectedly, or the process was force-killed for unknown reasons.

## 35. Lab Exercise B — `preStop` and SIGTERM Failure Modes

**Objective:** contrast well-coordinated shutdown against a truncated deadline.

### 35.1. Staging Kubernetes Scenarios

Compare two configurations:

- **A:** `terminationGracePeriodSeconds` accommodates a short `preStop` plus the graceful phase.
- **B:** `preStop sleep` consumes almost the entire grace period.

Run identical synthetic load including one valid slow request.

### 35.2. Expected Observations

In B, the JVM risks force-kill before finishing the request/hooks, even though readiness and Pod termination events fired normally.

Treat this as a **hypothesis**; log actual events and timestamps rather than assuming results without running the test.

### 35.3. Signal Forwarding Scenario

Compare two staging images:

1. Exec-form `ENTRYPOINT` launching Java.
2. A shell wrapper that drops signal forwarding.

Record:

- Process tree and PID 1.
- Timestamp runtime sent TERM.
- Timestamp JVM logged shutdown start.
- Timestamp JVM exited.
- Whether forced KILL fired.

Build the broken shell wrapper strictly in isolated labs—never ship anti-patterns to production.

### 35.4. Key Lesson

If the JVM never receives SIGTERM, raising termination grace fixes nothing at the root. Fix signal delivery and verify shutdown hooks/lifecycles.

If Java receives SIGTERM yet fails to exit, inspect blocking hooks, threads, DB calls, or async tasks rather than tweaking the Dockerfile alone.

## 36. Pre-Production Graceful Shutdown Checklist

- [ ] Multi-replica architecture or documented maintenance window policy exists.
- [ ] Mapped exact traffic path across LB, Ingress, Service, mesh, or direct clients.
- [ ] Separated readiness, liveness, and startup probe behaviors.
- [ ] `DRAINING` state transitions before process termination when required.
- [ ] Readiness reflects actual application Context health.
- [ ] Never fail liveness to simulate draining.
- [ ] LB/Service deregistration verified with measured propagation windows.
- [ ] Monitoring tracks new requests arriving after drain markers.
- [ ] In-flight HTTP counters cover async request lifecycles accurately.
- [ ] WebSockets/SSE/long polling enforce protocol close/reconnect behavior.
- [ ] Background consumers pause new intake before stopping.
- [ ] Remaining jobs finish, checkpoint, or cancel within bounds.
- [ ] Broker acks and DB commits are idempotent.
- [ ] `HttpSession` continuity/loss policies explicitly defined.
- [ ] Session replication/external stores configured if required by app.
- [ ] Never treat sticky sessions as durable state.
- [ ] Large requests/uploads enforce timeouts and resumability where appropriate.
- [ ] JNDI pools close only after tasks finish using them.
- [ ] JVM reliably receives SIGTERM or service-stop controls.
- [ ] Docker `ENTRYPOINT`/wrappers forward signals cleanly.
- [ ] `preStop` hook commands exist and run inside the deployed image.
- [ ] `preStop` leaves adequate budget inside `terminationGracePeriodSeconds`.
- [ ] Spring Boot graceful timeout verified against your real version.
- [ ] Docker/systemd/Kubernetes grace timeouts properly budgeted.
- [ ] SIGKILL never used for routine stops.
- [ ] Timeouts/cancellation prevent indefinite shutdown hangs.
- [ ] Surviving nodes hold headroom across drains and scale-ins.
- [ ] Rolling `maxUnavailable`/`maxSurge` and PDB policies aligned.
- [ ] Service mesh/sidecar shutdown ordering tested.
- [ ] Correlation IDs, timestamps, and structured shutdown logs enabled.
- [ ] No `JSESSIONID`/Authorization secrets leaked in diagnostics.
- [ ] Per-node 5xx/p95/p99 and business outcome metrics tracked.
- [ ] Tested slow requests running across drain start.
- [ ] Tested requests arriving on keep-alive/HTTP2 connections post-drain.
- [ ] Tested WebSocket reconnects and queue redelivery if used.
- [ ] Tested forced `KILL`/crash recovery separately from graceful shutdown.
- [ ] Documented backend rollback/re-enable procedures.
- [ ] Runbook defines owners, abort criteria, and incident escalation.
- [ ] Never claim zero downtime without end-to-end evidence.

## 37. Summary

**Draining traffic before terminating the process** is an operational protocol spanning multiple layers, not a single shell command or Spring Boot property.

~~~text
NEW TRAFFIC
     |
     v
Load balancer / Service / Readiness
     |  (mark DRAINING, stop routing)
     v
Existing HTTP/async/WebSocket/background work
     |  (bounded wait, checkpoint, reconnect)
     v
SIGTERM / service stop
     |  (Tomcat + JVM lifecycle)
     v
JNDI pools, executors, other resources
     |  (bounded cleanup)
     v
Process exit
     |
     v
Verify SLO, data correctness and cluster capacity
~~~

Core principles:

1. **Withdraw new traffic before stopping the process.** Readiness and LB deregistration control routing; Tomcat Connector stop comes later.
2. **Allow propagation time.** Endpoint removal does not reach every ingress/proxy instantly, and keep-alive/HTTP2 sockets linger.
3. **Wait for active work within finite bounds.** HTTP async, WebSockets, SSE, background jobs, and DB transactions follow distinct lifecycles.
4. **Deliver the right signal to the JVM.** SIGTERM/Service Stop runs cleanup; SIGKILL skips hooks. PID 1 and wrappers must pass signals through.
5. **Coordinate all deadlines.** `preStop` eats Kubernetes grace period; Docker, systemd, Spring Boot, and proxies enforce separate timeouts.
6. **Graceful shutdown cannot guarantee zero lost or duplicate business data.** Pair with idempotency, durable storage, and crash recovery.
7. **Test under real load and watch every phase.** One clean process exit isn't enough; prove users on surviving nodes remain uninterrupted.

A Tomcat shutdown succeeds when **new requests stop routing to the departing node, active requests finish within budget, tasks and resources clean up cleanly, the JVM exits on time, and cluster-wide service quality continues meeting operational SLOs**.
