# Running in the Foreground in Containers and Forwarding Stop Signals

When Apache Tomcat runs as a service on a traditional server, administrators can use systemd or scripts to start, stop, and monitor the process. In **Docker** or **Kubernetes**, the operational model changes: the runtime manages the **container's main process**. When deploying a new version, scaling down replicas, or deleting a Pod, the system cannot simply "stop a web application" intuitively; it must **send a signal to the right process**, give Tomcat and the application enough time to close resources, and terminate the container within the deadline.

Therefore, two factors usually determine whether a deployment stops cleanly:

1. **Tomcat or the Java process must run in the foreground under direct supervision of the container runtime**, rather than being daemonized while keeping the container alive with a `tail -f` command.
2. **The stop signal (typically `SIGTERM` on Linux) must reach the exact Java process**, giving the JVM a chance to run shutdown hooks, Tomcat to stop Connectors/Contexts, the application to clean up background jobs, and the orchestrator to shift traffic elsewhere.

If a shell wrapper fails to forward the signal, the container may be forcefully killed with `SIGKILL` when the wait period expires. In that case, active requests can be severed, sessions lost, transactions retried redundantly, temporary files left uncleaned, and logs may omit a clear root cause. Conversely, **receiving SIGTERM alone does not guarantee "zero downtime"**: it must be coordinated with readiness, load balancer draining, request deadlines, session/WebSocket handling, and dependencies.

This lesson belongs to the **Services and Containers** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, focusing on Tomcat as a container runtime for Java web apps: from `catalina.sh run`, Dockerfiles, `ENTRYPOINT`/`CMD`, PID 1, and POSIX signals to graceful shutdown in Docker Compose, Kubernetes, and production verification steps.

> Scope: Docker/Kubernetes examples assume **Linux containers**. On Windows containers, the signal model and stop behavior differ; do not apply `SIGTERM` examples verbatim. Commands and attributes depend on Tomcat, JDK, Docker, and Kubernetes versions; always verify the image and orchestration runtime in use. Code, YAML, and Dockerfiles below are **templates to customize/test**, not evidence of execution on a live system.

## 1. What Does Foreground Mean in a Container?

**Foreground** here means the process executing Tomcat/Java **does not intentionally detach from the process tree monitored by the container runtime**. When the main process exits, the container terminates; when the runtime sends a stop signal, the process receives it and has a chance to handle it.

Consider two startup approaches:

~~~mermaid
flowchart TD
    R[Docker / container runtime] --> G{Startup approach}
    G -->|Correct: foreground| J[Java / Tomcat process]
    G -->|Wrong: daemonize + tail| S[Shell PID 1]
    S --> B[Tomcat background process]
    S --> T[tail -f log file]
    R -.->|SIGTERM to PID 1| S
    R -.->|If PID 1 is Java| J
    S -.->|May not forward signal| B
~~~

### 1.1. When Tomcat Runs in the Foreground

A container running `catalina.sh run` or `java -jar application.jar` properly has these characteristics:

- The container has a single process continuously monitored by the runtime; when the main process dies, the container does not pretend to be healthy merely because a `tail` command remains alive.
- Startup and error output can be attached to stdout/stderr for log collection systems to ingest.
- The container runtime has a clear path to send the stop signal to PID 1; if Java is PID 1 or an init/wrapper forwards properly, the JVM receives the stop request.
- Process exit codes better reflect application state, making restart policies, health probes, and alerts meaningful.
- During redeployment, graceful stop can be executed deliberately with a deadline and exit timing observed.

**Foreground does not strictly require Java to always be PID 1.** If a minimal init process like `tini` or `docker run --init` is used, init can be PID 1 and **forward signals + reap zombie children** for Java. The essential requirement is that the process tree and signal flow are correct.

### 1.2. A Container Does Not Need `service tomcat start`

In a VM with an init system, `service tomcat start` or `systemctl start tomcat` may launch a daemon and return control to the shell. However, inside a minimal container, systemd usually does not run; using VM-style service management commands can fail or cause PID 1 not to represent Tomcat.

Do not design:

~~~dockerfile
# WRONG: script starts daemon then keeps container alive with tail.
CMD ["sh", "-c", "catalina.sh start && tail -f /usr/local/tomcat/logs/catalina.out"]
~~~

Because:

- `catalina.sh start` normally starts Tomcat in background/daemon-style mode.
- PID 1 is shell/tail or a wrapper, not the JVM lifecycle directly.
- If the JVM dies, `tail` may keep running; the container looks alive even though the app is broken.
- `docker stop` may send SIGTERM to shell/tail without reaching the JVM.
- Exit status propagation, logging, and cleanup become unreliable.

## 2. Distinguishing `catalina.sh run`, `start`, and `stop`

Standalone Tomcat provides scripts such as `catalina.sh`, `startup.sh`, and `shutdown.sh` in `CATALINA_HOME/bin`. When using Linux container images, how scripts are invoked directly affects the process tree.

| Command | Intent | In containers |
|---|---|---|
| `catalina.sh run` | Start Tomcat in the foreground | **Usually suitable** when using standalone Tomcat images |
| `catalina.sh start` | Start Tomcat in the background | Unsuitable as the main command without a proper supervisor |
| `startup.sh` | Wrapper invoking traditional startup | Should not be used as the container's main command |
| `catalina.sh stop` | Attempts to stop running Tomcat via script/bootstrap mechanism | Does not replace the runtime sending SIGTERM to the foreground process |
| `shutdown.sh` | Standalone Tomcat server shutdown wrapper | Only suitable when Tomcat's control prerequisites are configured |

### 2.1. `catalina.sh run`

Example running Tomcat in a configured directory:

~~~bash
cd /usr/local/tomcat
bin/catalina.sh run
~~~

In many Tomcat builds, the script's `run` branch ends with **`exec` into the Java process** to keep the JVM as the main process. Do not assume from the script name alone that every image or custom wrapper produces the exact same process tree: verify in practice via `docker top`, `/proc/1/cmdline`, or equivalent runtime tools.

`run` **is not a command to keep Tomcat in an artificial loop**. If Tomcat exits, the main command should terminate so the container can restart/alert. A stopped Tomcat must not be masked by a secondary process still running.

### 2.2. `catalina.sh start`

This command is meant for daemon/background server management:

~~~bash
# Do not use as the sole main command in a container.
bin/catalina.sh start
~~~

If the script returns early, PID 1/the command finishes and the container shuts down immediately. A workaround like appending `tail -f` only breaks lifecycle management. If a supervisor is genuinely needed for multiple processes, use a tested supervisor capable of restarting, reaping, and forwarding signals rather than appending `tail`.

### 2.3. `catalina.sh stop` and the Shutdown Port

Standalone Tomcat historically supported stop control via `<Server port="..." shutdown="...">` and bootstrap control. Many production deployments **disable the shutdown port** with `port="-1"` to avoid exposing an unnecessary management channel.

Therefore:

- `catalina.sh stop` does not always work in every image/configuration.
- It is not Docker/Kubernetes's default API for stopping containers.
- Do not enable a public shutdown port just to stop containers; that creates unnecessary attack surface.
- If the image is designed for SIGTERM/PID 1 management, use the container runtime's stop lifecycle.
- Tomcat's behavior with JVM shutdown hooks, connector pauses, and request draining must be verified against your actual version and app.

## 3. PID 1 and Signal Propagation in Linux Containers

In a container's Linux PID namespace, process ID 1 has special responsibilities and semantics. The container runtime normally sends the stop signal to the **main process/PID 1** it manages. If PID 1 is a shell script and the JVM is a child process, the JVM does not automatically receive SIGTERM as expected.

### 3.1. Exec Form and Shell Form

Docker supports two forms of `ENTRYPOINT`/`CMD`:

~~~dockerfile
# Exec form: invokes the program directly without wrapping in a shell.
ENTRYPOINT ["java", "-jar", "/app/orders-service.jar"]
~~~

~~~dockerfile
# Shell form: invokes via the shell configured by the image/runtime.
ENTRYPOINT java -jar /app/orders-service.jar
~~~

**Exec form is the safer and more predictable choice for a Java program.** Shell form usually runs via `/bin/sh -c`; the shell may not forward signals or wait for children properly. Some shells optimize by `exec`-ing the final command, but do not rely on that behavior as a portability guarantee.

When using shell logic for complex startup tasks, explicitly end the script with `exec` to replace the shell with the Java/Tomcat process.

### 3.2. `exec` vs. Spawning a Subprocess

Incorrect script:

~~~sh
#!/bin/sh
set -eu

echo "Starting orders..."
java -jar /app/orders-service.jar
# The shell stays as parent; signals to the shell are not forwarded reliably.
~~~

Correct script when no supervisor is needed:

~~~sh
#!/bin/sh
set -eu

echo "Starting orders..."
# Fast, bounded prep steps that do not run in the background.
exec java -jar /app/orders-service.jar
~~~

`exec` replaces the shell process with the Java program, **without spawning a Java child underneath the shell**. With a wrapper script invoked as PID 1, Java becomes PID 1; this ensures Docker stop signals reach the JVM directly.

### 3.3. Wrapper Forwarding All Arguments

If an image needs to keep `ENTRYPOINT`/`CMD` flexibility, use:

~~~sh
#!/bin/sh
set -eu

# Example required prep steps; do not background-start Tomcat here.
exec "$@"
~~~

Corresponding Dockerfile:

~~~dockerfile
COPY docker/entrypoint.sh /opt/entrypoint.sh
RUN chmod 0755 /opt/entrypoint.sh

ENTRYPOINT ["/opt/entrypoint.sh"]
CMD ["catalina.sh", "run"]
~~~

Here `"$@"` preserves each individual argument without concatenating them into an error-prone string. With `exec "$@"`, the script's main process is replaced by the `CMD` command. This **only works when the script genuinely ends with `exec`** and does not leave another shell or daemon behind.

### 3.4. Why Avoid `nohup`, `&`, and `tail`?

Patterns like these commonly cause trouble:

~~~sh
# Not recommended for main processes:
nohup java -jar app.jar >/tmp/app.log 2>&1 &
tail -f /tmp/app.log
~~~

`&` detaches the JVM from the process tracked by the container. `nohup` mainly deals with `SIGHUP` and does not teach the runtime how to perform a graceful stop. `tail` can stay alive after the JVM dies; shutdown deadlines and exit codes become misleading. If background operation is needed elsewhere, let systemd/a service supervisor manage it rather than treating a log file as container "liveness".

## 4. When Is an Init Process Like `tini` Needed?

In a container with only the JVM, running `java -jar`/`catalina.sh run` as the main process is usually sufficient for signals. However, a program may spawn **child processes** (e.g., invoking a native converter), and PID 1 on Linux is responsible for **reaping orphaned zombie children**. A minimal init process helps by:

- Forwarding SIGTERM/SIGINT to child processes or the process group per configured mode.
- Reaping zombie processes so process table entries do not accumulate.
- Returning the application's exit code to the container runtime per supervisor behavior.
- Avoiding running a full systemd inside an application container.

Docker provides an option:

~~~bash
docker run --init \
  --name orders-demo \
  -p 127.0.0.1:8080:8080 \
  registry.example.test/orders-service:tested
~~~

`registry.example.test` and tag `tested` are **illustrative placeholders**, not a real public image. With `--init`, **PID 1 may be init** and Java is its child. That is valid as long as init is designed and verified to forward signals and exit codes properly.

**Not every process manager is allowed to be injected automatically in Kubernetes.** If packaging `tini` into an image/entrypoint, include a reviewed binary version and verify it actually forwards signals on Pod termination. Do not add a supervisor merely out of fear of "Java as PID 1": decide based on the real process tree and child-reaping requirements.

### 4.1. Cases Init Cannot Fix by Itself

- Custom Java threads ignoring `interrupt` or blocked indefinitely on I/O.
- Spring/Tomcat lacking graceful shutdown logic.
- Background queue consumers still accepting messages as the process exits.
- Non-idempotent external side effects.
- Proxies sending new requests to an instance already draining.
- Container hit by SIGKILL/OOMKill before tasks complete.

Init helps with **signal and child process management**, not application lifecycle logic.

## 5. The `docker stop` Sequence: SIGTERM, Grace Period, SIGKILL

For Linux containers without custom stop signals, running `docker stop` causes Docker to send **SIGTERM** to the main process, wait for a grace period, and then issue **SIGKILL** if the container has not stopped. An image may declare `STOPSIGNAL` and CLI/Compose may adjust the wait time. Always verify the **effective stop signal** rather than assuming every image uses defaults.

~~~mermaid
sequenceDiagram
    participant O as Docker runtime
    participant P as PID 1 (Java or init)
    participant J as JVM / Tomcat
    participant A as Web application
    O->>P: Stop signal (typically SIGTERM)
    alt PID 1 is Java
        P->>J: JVM starts shutdown
    else PID 1 is init
        P->>J: Init forwards signal
    end
    J->>A: Stop lifecycle / cleanup hooks
    A-->>J: Close DB/SDK, stop tasks, release resources
    J-->>O: Process exits within grace period
    opt Stop deadline exceeded
        O->>P: SIGKILL (no Java cleanup)
    end
~~~

### 5.1. SIGTERM Is Not SIGKILL

- **SIGTERM (15):** asks the process to terminate; on standard JVMs it triggers Java shutdown. This is the window for Tomcat to stop services and the app to clean up.
- **SIGINT (2):** typically sent on Ctrl+C in a terminal, which can also trigger shutdown; do not treat Ctrl+C behavior as proof that Docker stop behaves identically.
- **SIGKILL (9):** kernel terminates the process uncatchably; Java shutdown hooks and `finally` blocks in killed threads **have no chance to run**.
- **OOMKill:** when a container/cgroup runs out of memory, the process can be killed abruptly without graceful cleanup.
- **Custom signals:** Dockerfile `STOPSIGNAL` or runtime stop signals may differ; use only with an explicit application contract.

Do not infer "container exit code 143 guarantees cleanup succeeded." Exit codes typically reflect why a process exited per shell/runtime convention (e.g., 128 + signal), yet how the JVM handles signals and what code it returns can vary; cross-check **logs, events, OOM flags, and application state**.

### 5.2. Running Stop with an Intentional Deadline

~~~bash
# Use only on staging/test containers created for practice.
docker stop --time 45 orders-demo
docker inspect --format '{{.State.ExitCode}}' orders-demo
docker logs --tail 100 orders-demo
~~~

Depending on Docker version, `--time`/`-t` configures seconds to wait before killing. Never use `docker kill -s KILL` as a "standard shutdown"; it skips cleanup and is only suited for controlled fault injection or special incident runbooks.

### 5.3. Stop Signals Do Not Automatically Drain Traffic Cleanly

In standalone Docker, the runtime sends SIGTERM to the container **without understanding external load balancer HTTP routing logic**. With Nginx/an LB, remove the instance from traffic before or during stop. If the proxy keeps forwarding connections to a closing instance, users may see `502`/`503`/resets even though the JVM received SIGTERM properly.

## 6. Java Shutdown Hooks and Tomcat Lifecycle

A Java process can register `Runtime.addShutdownHook(...)`. When the JVM shuts down under supported conditions, hooks execute to close resources. Standalone Tomcat has container lifecycle/shutdown mechanisms; Spring Boot likewise registers shutdown steps for its ApplicationContext and embedded server.

Do not oversimplify as: **"JVM received SIGTERM → all HTTP requests finish successfully."** The JVM only initiates shutdown. Stopping Connectors, Contexts, background threads, and supporting graceful requests depend on Tomcat/Boot versions, workloads, and configuration.

### 6.1. Standalone Tomcat in Containers

When Java receives the signal, Tomcat may execute steps such as:

1. Starting shutdown via the JVM/container lifecycle.
2. Stopping/closing Connectors per configured Tomcat mechanism.
3. Stopping Contexts: Servlet/Filter/listener lifecycle callbacks run where supported.
4. Closing JNDI resources, threads, and background components **owned by Tomcat**.
5. Exiting the JVM once remaining non-daemon activity stops blocking exit.

**Do not assume an absolute ordering of all callbacks.** For example, if a `ServletContextListener` needs an SDK to flush data, ensure resources are not closed prematurely; if the app creates its own SDKs/Executors, it must manage their shutdown itself. Tomcat does not know about every resource created by libraries.

### 6.2. Spring Boot Embedded Tomcat

Spring Boot supports graceful shutdown across compatible framework/embedded server versions. An example Boot 3 configuration:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

The goal is to let active requests finish within the shutdown phase timeout instead of abruptly closing everything, within the capabilities of embedded Tomcat and the framework.

Still verify:

- Readiness and the load balancer stop routing new requests to the shutting-down instance.
- HTTP workers and asynchronous request handling complete within the timeout.
- HTTP/JDBC SDKs, message consumers, and schedulers stop cleanly in lifecycle hooks.
- WebSocket/SSE and long polling have explicit close and reconnect policies.
- Total shutdown duration **does not exceed** the Docker/Kubernetes grace period.

`spring.lifecycle.timeout-per-shutdown-phase` does not grant an automatic "extension" respected by Kubernetes. If the Pod receives SIGKILL at 30 seconds while Boot waits up to 60 seconds, application cleanup gets cut off at the Pod deadline.

### 6.3. Avoid Uncontrolled Duplicate Shutdown Hooks

When an app already has a Spring Boot lifecycle, do not register an extra JVM hook calling `Tomcat.stop()` on a server owned by Spring: it risks double shutdown, races, or ordering bugs. With raw bare embedded Tomcat, a hook may need to be registered once by the app; with Boot, prefer `@PreDestroy`, `DisposableBean`, or Spring lifecycle APIs for app resources.

A JVM shutdown hook **cannot replace `ServletContextListener.contextDestroyed()` for hot WAR redeploys**: hot redeployment can stop a single Context while the JVM keeps running, whereas JVM shutdown hooks run on process shutdown.

## 7. Dockerfile for Foreground Standalone Tomcat

An illustrative Dockerfile placing a WAR into a Tomcat image and starting via `catalina.sh run`:

~~~dockerfile
# Select an approved Tomcat/JDK patch/digest before release.
FROM tomcat:10.1-jdk17-temurin

# Assumes target/orders.war was built by a separate pipeline.
COPY target/orders.war /usr/local/tomcat/webapps/orders.war

EXPOSE 8080
STOPSIGNAL SIGTERM

# Main container command; do not use startup.sh or tail -f.
CMD ["catalina.sh", "run"]
~~~

**This is an illustrative Dockerfile not built/tested at writing time.** Image tags can shift over time; in CI/production, pin a security- and license-verified image digest, run dependency/CVE scans, and smoke-test the built image.

The WAR is placed at `/usr/local/tomcat/webapps/orders.war` per the example image layout, so it usually serves under Context path `/orders` when deployed cleanly. Official/enterprise images may alter `CATALINA_BASE`, auto-deploy policies, and app directories, so **inspect your specific image/runtime**.

### 7.1. Run Non-Root and Design Writable Paths

A base image may start as root or a vendor default user. For production, run under a non-root UID—but do not simply add `USER 10001` and assume everything works:

- Tomcat needs read access to configs, WARs, JARs, and keystores/truststores.
- Tomcat/the app may need write access to logs, `work/`, `temp/`, and upload staging.
- Read-only root filesystems need writable paths/volumes mounted with proper permissions.
- Ports below 1024 and Linux capabilities have distinct rules; an 8080 listener is usually more convenient.
- File ownership and `fsGroup`/`securityContext` must align between image and runtime.
- Avoid mounting host sockets/Docker daemon or unnecessary secrets into the container.

**Never run as root just to fix a permission error on a temporary directory.** Identify which paths need writes, grant minimal permissions, and test under the actual UID.

### 7.2. Logs: Foreground vs. Redirecting to Files

`catalina.sh run` makes JVM output easily visible on stdout/stderr, yet **Tomcat JULI and AccessLogValve may still write separate files per config**. `docker logs` does not automatically collect files inside `logs/` or files created by AccessLogValve.

A logging strategy may include:

- Console/structured application logs sent to stdout/stderr.
- Tomcat internal logs routed/collected per logging configuration.
- HTTP access logs at the ingress or Tomcat, with retention and request IDs.
- Avoiding duplicate writes to both stdout and multiple files unnecessarily.
- Bounding disk/log sizes, access rights, and sensitive fields (Authorization, cookies, payloads).

Never keep a container alive with `tail -f catalina.out` just to "show logs". Fix the logging pipeline instead of breaking process lifecycles.

## 8. Dockerfile for Executable JAR with Embedded Tomcat

With Spring Boot or raw embedded Tomcat, the main process can be `java -jar`. Example:

~~~dockerfile
# In CI, pick a JDK/JRE base image with a verified digest.
FROM eclipse-temurin:17-jre

WORKDIR /app
COPY target/orders-service.jar /app/orders-service.jar

USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM

ENTRYPOINT ["java", "-jar", "/app/orders-service.jar"]
~~~

The example assumes a runnable JAR with manifest/launcher and packaged dependencies. There is no standalone Tomcat in the image; Tomcat starts inside Spring Boot/application `main`.

Deployment prerequisites:

1. The JAR runs cleanly in a clean runtime without Maven cache dependencies.
2. Application logs route clearly to stdout/stderr or configured collectors.
3. Resource directories are writable if the app uses temp/uploads/access logs.
4. Spring Boot graceful shutdown is configured and tested; `ENTRYPOINT` solves **signal delivery**, not request draining by itself.
5. Ports and `server.address` match container networking.
6. JVM memory limits leave headroom for native memory, metaspace, direct buffers, and thread stacks outside heap.
7. Build artifacts contain no plaintext secrets or private keys.

### 8.1. Differences from WAR on Standalone Tomcat

| Question | WAR + `catalina.sh run` | Executable JAR + `java -jar` |
|---|---|---|
| Who creates Tomcat? | Catalina bootstrap of standalone Tomcat | Application main/framework |
| Where do server configs usually live? | `CATALINA_BASE/conf`, image/environment | `application.properties`, environment, Java code |
| Who manages JVM shutdown? | Tomcat bootstrap/JVM/container | Spring Boot/app main/JVM/container |
| Can you hot-redeploy WAR inside JVM? | Possible, per deployment policy | Typically replaces entire process/JAR |
| Does every Tomcat update require app rebuild? | Not necessarily, if Tomcat is external to WAR | Usually yes, as Tomcat is a dependency |
| Are default access logs in the same place? | Per Catalina/JULI/Valves config | Per embedded server/framework logging setup |
| Does foreground matter? | Yes | Yes |

**Takeaway:** deployment artifacts differ, yet PID 1, signal delivery, and termination deadline requirements remain unchanged.

## 9. Docker Compose: Stop Signals and Grace Periods

Docker Compose can describe stop behavior for a service, though that does not replace graceful shutdown inside Tomcat. Illustrative example:

~~~yaml
services:
  orders:
    image: registry.example.test/orders-service:approved
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      SERVER_PORT: "8080"
~~~

Image values are placeholders. Meanings:

- `init: true` asks the runtime to add a small init process where supported by Compose/Docker to forward signals/reap children. Not every app needs it.
- `stop_signal: SIGTERM` selects the Linux stop signal; image and orchestrator still require runtime testing.
- `stop_grace_period: 45s` allows a wait interval before forced termination if the process has not exited.
- Binding `127.0.0.1:8080:8080` publishes only on the illustrative host's loopback, reducing direct public backend exposure; another ingress setup may use internal networks without host ports.
- `SERVER_PORT` takes effect only if the app supports matching property binding (e.g., Spring Boot). For standalone Tomcat WARs, Connector config normally resides in `server.xml`/image config rather than reading `SERVER_PORT`.

### 9.1. Stopping Compose and Observing

~~~bash
# In a practice/staging environment you manage:
docker compose up -d
docker compose ps
docker compose stop
docker compose logs --tail=100 orders
~~~

The expectation is that the Java/Tomcat process receives the stop signal, logs lifecycle events, and exits within the deadline. If the container gets forcefully killed after 45 seconds, investigate in-flight requests, SDK I/O, thread shutdown, or signal forwarding instead of raising the timeout endlessly.

### 9.2. Restart Policy Is Not a Graceful Stop Policy

`restart: on-failure` or `restart: unless-stopped` only governs restarting under specific conditions. It **does not guarantee** active requests finish, does not push signals past shell wrappers, and can trap a broken service in an endless startup loop. Monitor liveness/readiness and restart loops rather than equating "container Up" with a healthy service.

## 10. Kubernetes: Pod Lifecycle During Termination

When a Pod is deleted during a rollout, scale-down, node drain, or other trigger, Kubernetes executes termination with a **grace period**. A simplified Linux flow:

1. The Pod enters the Terminating state; endpoint traffic must be withdrawn from load balancing.
2. If the container has a `preStop` hook, kubelet runs the hook within the termination grace window.
3. The runtime sends the stop signal to the container process (usually SIGTERM on Linux).
4. The app/Java/Tomcat executes graceful shutdown, stops accepting new work, and releases resources.
5. If the deadline expires, the runtime/kernel forcefully terminates the process; cleanup is no longer guaranteed.
6. Once containers have stopped, the system finishes Pod deletion via controllers/kubelet.

~~~mermaid
sequenceDiagram
    participant A as Kubernetes API / Controller
    participant E as EndpointSlice / Ingress / LB
    participant K as Kubelet
    participant P as Container PID 1
    participant T as JVM / Tomcat
    A->>K: Pod deletion/rollout
    A->>E: Endpoint terminating, exclude from new traffic
    Note over E: Routing rules have propagation delay
    K->>K: Grace timer starts
    opt preStop hook present
        K->>P: Execute preStop action
    end
    K->>P: Stop signal (typically SIGTERM)
    P->>T: Java receives signal or init forwards
    T->>T: Pause/stop server, cleanup jobs
    T-->>K: Java exits
    opt Grace period exceeded
        K->>P: SIGKILL
    end
~~~

**Important distinction:** `preStop` runs **before** the container's stop signal under normal lifecycle and **consumes the same termination grace period** rather than adding a separate wait budget. When the hook runs slowly, Java has less time to shut down. Kubernetes has a brief extension in some hook-exceeding scenarios depending on version/runtime, but applications must never rely on that extension.

### 10.1. Endpoints and Readiness During Termination

When a Pod is marked terminating, Kubernetes updates endpoint conditions so load balancers avoid picking it for **new** traffic; in EndpointSlice, terminating endpoints have readiness flags excluding them from normal traffic. However:

- Endpoint updates do not reach kube-proxy, ingress controllers, cloud load balancers, or clients instantaneously.
- Established TCP/HTTP keep-alive connections may continue sending requests depending on L7 proxy/server behavior.
- Readiness=false cannot be treated as proof that all in-flight requests finished.
- An external ingress may run its own health-check/draining interval.
- Applications using long polling/WebSockets/SSE require explicit close/reconnect contracts.

Hence, once shutdown begins, the application must **reject/bound new work properly** and finish active requests within the deadline; infrastructure must allow reasonable propagation/draining time.

### 10.2. Setting `terminationGracePeriodSeconds`

Example in Pod spec:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

60 seconds is illustrative only. It must account for:

- Time for the load balancer/ingress to remove the endpoint.
- Time for any `preStop` hook used.
- Time for the app to complete allowable in-flight requests.
- Time to close the Servlet Context, Executors, and SDK/DB pools.
- Time to flush logs, commit/ack messages, and reserve a safety margin.

Do not assume an unbounded request lasting many minutes can remain "graceful". Multi-minute workflows should become durable async jobs with appropriate response semantics rather than forcing Pods to wait indefinitely.

### 10.3. `preStop` Is Not a Magical Draining Switch

A common practical pattern adds a brief delay in `preStop` to allow endpoint propagation:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 5"]
~~~

This is **not** a default recommendation for every cluster. It makes sense only if you have measured/verified that 5 seconds is needed before the signal, and the image actually contains `/bin/sh` and `sleep`. It **reduces remaining time** for Java shutdown. On a distroless image without a shell, this hook fails.

Another option is having `preStop` call an internal endpoint to put the app into draining state, but that endpoint must be **securely implemented and authenticated**, with idempotency, timeouts, auditing, and race protection. Never expose a public endpoint allowing outsiders to take the service down.

### 10.4. Minimal Deployment Example

The YAML below demonstrates core mechanics and is **not a production-ready manifest**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: registry.example.test/orders-tomcat:approved
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /orders/health/live
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /orders/health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /orders/health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
~~~

**This works only if** the WAR/app actually provides `/orders/health/live` and `/orders/health/ready` with appropriate semantics. Replace placeholder images with real images/versions/digests; size CPU/memory limits from load tests rather than copying blindly.

- **Startup probe** prevents premature liveness restarts while Tomcat boots; window derives from period/failure threshold and related settings.
- **Liveness** checks whether the process/Servlet can still function; avoid hard database checks if brief DB blips would trigger fleet-wide restarts.
- **Readiness** indicates whether the instance can serve traffic per contract, considering essential dependencies while avoiding flapping/dropping all endpoints when a downstream glitches.
- **Resources** and memory limits need headroom for native/direct buffers, metaspace, threads, and non-heap memory.
- This manifest omits Service/Ingress, RBAC, `securityContext`, volume mounts, autoscaling, network policies, anti-affinity, and secret injection—all required for production.

### 10.5. Do Not Confuse `preStop` with a Java Shutdown Hook

| Mechanism | Where it runs | When | What it does not guarantee |
|---|---|---|---|
| Kubernetes `preStop` | Kubelet/container hook action | Before stop signal in termination lifecycle | Does not guarantee Java stops cleanly |
| `SIGTERM` | OS/container runtime to process | When runtime asks process to stop | Does not complete in-flight HTTP alone |
| JVM shutdown hook | Java process | When JVM starts shutdown under supported paths | Does not run after SIGKILL/OOMKill |
| Spring Boot graceful | Spring context/embedded web server | On ApplicationContext close | Does not stop all custom workers automatically |
| `ServletContextListener.contextDestroyed` | Servlet container | When Context stops | Cannot clean up SDKs outside app scope |
| LB draining | Proxy/LB/service discovery | When endpoint leaves rotation | Does not complete non-idempotent business logic |

Do not offload all shutdown responsibility onto a single layer; layers must coordinate with clear order and deadlines.

## 11. Stop Time Budget: Calculate Before Deploying

A workflow might allocate a **60-second termination grace period** to give the app a chance to close. Hypothetical example (not production measurements):

| Stage | Expected budget in scenario | Notes |
|---|---:|---|
| Endpoint propagation/preStop | 5 seconds | Ingress-dependent; use only with evidence |
| In-flight requests with deadline | 35 seconds | Should be below grace period and business deadline |
| Stop listeners/background jobs, SDK pools | 10 seconds | Steps may overlap, though never assume so |
| Logging/close/margin | 10 seconds | Buffer for stop lifecycle |
| **Total budget** | **60 seconds** | Maximum; completion not guaranteed in every case |

In practice, steps are not strictly linear and carry runtime overhead/side effects. The budget clarifies **the finite window the app has to finish** and ensures no internal timeout exceeds the orchestrator's deadline.

If `server.shutdown=graceful` waits 45 seconds, `preStop` takes 15 seconds, and background jobs need 20 seconds, a 60-second grace period will run short. Adjust the overall design rather than raising one property alone and assuming stop is safe.

### 11.1. Long-Lived HTTP Requests and Streaming

Different connection types behave differently during shutdown:

- **Short requests:** typically finish if no new requests arrive and deadlines suffice.
- **Large file uploads:** may read slow client bodies; enforce size, rate, and request timeouts.
- **SSE/long polling:** hold responses open for long spans; need close/retry protocols without indefinite waits.
- **WebSockets:** long-lived connections requiring reconnect/close-code notifications and subscription/state refresh.
- **HTTP/2 multiplexing:** multiple streams share a connection; verify graceful handling in your proxy/Tomcat versions.
- **Asynchronous Servlet tasks:** HTTP worker thread may be idle while the task runs; manage `AsyncContext` deadlines/cancellation and executor shutdown.
- **Message consumers:** not HTTP requests, yet may process messages; stop consumption and handle ack/retry and ownership.

"Stopped accepting new connections" does not mean "no work remains in progress", especially in apps with asynchronous executors.

## 12. App Cleanup When Tomcat Stops a Context

Tomcat invokes lifecycle hooks when a Context stops; the application must clean up resources it created. Example of a webapp with a WAR-owned scheduled refresh task:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

@WebListener
public final class RefreshLifecycleListener
        implements ServletContextListener {
    private ScheduledExecutorService scheduler;
    private ScheduledFuture<?> task;
    private final AtomicBoolean stopping = new AtomicBoolean();

    @Override
    public void contextInitialized(ServletContextEvent event) {
        scheduler = Executors.newSingleThreadScheduledExecutor();
        task = scheduler.scheduleWithFixedDelay(
            () -> {
                if (stopping.get()) return;
                // Illustrative only: real tasks need I/O timeouts.
                refreshCacheSafely();
            },
            5, 60, TimeUnit.SECONDS);
    }

    private void refreshCacheSafely() {
        // Business logic with its own deadline and retry policy.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopping.set(true);
        if (task != null) task.cancel(true);
        if (scheduler == null) return;

        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
                if (!scheduler.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Background refresh did not stop in time");
                }
            }
        } catch (InterruptedException interrupted) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This uses `jakarta.servlet.*` (Tomcat 10+); Tomcat 9 uses `javax.servlet.*`. The code illustrates lifecycle only; each scheduled task must still **cooperate with interruption**, enforce I/O timeouts, and avoid data inconsistency if cancelled. `shutdownNow()` cannot forcibly unblock threads stuck inside native libraries/drivers.

### 12.1. Resources Must Be Closed by Their Owner

| Resource | Owner | When Tomcat/Context stops |
|---|---|---|
| WAR-created Scheduler/Executor | Webapp | Stop new tasks, cancel, shutdown, and await |
| Per-request `ThreadLocal`/MDC | Code/Filter setting values | `remove()` in `finally` on the exact thread |
| Tomcat-created JNDI DataSource | Tomcat Context/factory | Container stops resource; app still closes logical connections |
| App-created HikariCP/DataSource | Spring/app | Close in app lifecycle hooks |
| HTTP client/gRPC/Netty SDK | Creating app component | Close/stop per library API |
| Queue consumer | Message processing subsystem | Stop receiving, handle ack/rollback, close |
| App-owned JMX/metrics/logging | Registering component | Flush/unregister/stop with deadline |
| Shared Tomcat Connector/Executor | Tomcat server | Never stop arbitrarily from a single WAR |

Do not shut down a shared Tomcat Executor from one WAR's Servlet listener just because that Context is undeployed. Conversely, do not expect Tomcat to magically clean up an app-created scheduler.

### 12.2. Do Not Run Long Requests/Transactions in Shutdown Hooks

`ServletContextListener.contextDestroyed()` or Spring `@PreDestroy` is not the place to launch a multi-minute batch job. Infrastructure is already draining traffic and the termination clock is ticking. Cleanup must be brief, idempotent, time-bounded, and fail-safe.

For an in-flight payment transaction whose outcome is unknown, interrupting alone does not roll it back. Use idempotency keys, business recovery/job states, and a durable source of truth to prevent duplicate operations after restart.

### 12.3. Shutdown Hooks Cannot Survive SIGKILL

All Java cleanup mechanisms have limits: sudden process kills, node power loss, or kernel OOMs prevent hooks from running. Therefore, production design requires:

- Not relying on local memory to hold high-value durable transactions.
- Crash recovery and retries backed by idempotency.
- TTLs/leases on process-held resources.
- Post-crash cleanup for temp files or orphaned jobs.
- Ways to verify the business outcome of requests where the client lost the response.

"Configured graceful shutdown" is **best-effort within a deadline**, not a substitute for crash consistency.

## 13. Readiness, Liveness, and Draining: Three Distinct Concepts

A Service/Pod can remain liveness=healthy yet **should no longer receive new requests** because it is about to terminate.

| Concept | Question | Example |
|---|---|---|
| Liveness | Is the process/app basically capable of running? | Can Tomcat serve a health response? |
| Readiness | Should this instance accept new user traffic? | Startup complete, not draining, essential dependencies met |
| Startup probe | Allow warm-up before liveness enforcement? | Bounded boot migrations, classloading, cache warming |
| Draining | How to stop new work while finishing old work? | LB endpoint removal, keep-alive policy, in-flight grace |
| Termination | When must the process stop completely? | SIGTERM + shutdown deadline, then forced kill |

Liveness should not depend heavily on a shared database: if the DB goes down, restarting every Tomcat Pod simultaneously creates a **restart storm** and worsens the outage. Readiness must also be designed carefully so all backends are not pointlessly removed during shared downstream outages.

### 13.1. App-Controlled Readiness Flip

If operations need the app to proactively switch to draining before stop, keep an internal state:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class ServiceAvailability {
    private static final AtomicBoolean DRAINING = new AtomicBoolean();

    public static boolean isReady() {
        return !DRAINING.get();
    }

    public static void beginDrain() {
        DRAINING.set(true);
    }

    private ServiceAvailability() {}
}
~~~

This is an illustrative state holder only. Integrate it with your readiness endpoint and framework lifecycle; with Spring Boot, prefer availability events/Actuator readiness models over an ad-hoc flag. Never expose a public endpoint letting arbitrary clients call `beginDrain()` to cause denial of service; drain controls must be protected by trusted networks/authentication and audited.

### 13.2. When to Report Not-Ready

Some clusters mark endpoints terminating before Java receives SIGTERM. The app might not report not-ready on its readiness endpoint before receiving the signal; that alone is not the only concern. What must be verified is that **the load balancer stops picking the stopping backend during the danger window**, and if stray requests still arrive, the app rejects/handles retries cleanly.

Do not write `preStop sleep 30` and assume "draining finished"; measure actual propagation, connection reuse, and error rates.

## 14. Sessions, WebSockets, and In-Flight Work During Container Replacement

### 14.1. Sessions Living in RAM

A Tomcat instance storing sessions in local memory loses them when the process is replaced unless state preservation is configured. Across multiple replicas:

- Sticky sessions keep a user on one node until that node stops, but **do not survive node loss**.
- Distributed session stores or session replication carry serialization, consistency, and security requirements.
- Authentication may require client re-login/token refresh per policy.
- `JSESSIONID` cookie security, session fixation defenses, and logout semantics must remain intact.

Do not judge graceful shutdown successful merely because the last request returned HTTP 200 while users unexpectedly lost login state afterward.

### 14.2. WebSockets and SSE

When a node stops, long-lived connections must be closed or transitioned in ways clients understand:

1. Stop accepting unbounded new WebSocket connections during drain.
2. When using protocol-level closing handshakes, send appropriate close codes/reasons without leaking internal info.
3. Clients implement reconnect backoff/jitter and restore subscriptions/state by ID.
4. Unacknowledged messages use durable storage/replay per business semantics.
5. Test traffic spikes when many clients reconnect simultaneously after a rolling update.

Even with a 60-second JVM window, a WebSocket can last hours. You cannot wait for every client to "disconnect on its own" before deleting a Pod; establish a **close/reconnect contract**.

### 14.3. External Jobs and Message Consumers

If a Tomcat WAR also runs message broker consumers, stopping the HTTP Connector **does not prove** consumers stopped receiving messages. Stop polling/subscriptions, resolve in-flight messages via proper ack/rollback, close clients, and ensure two code versions do not concurrently execute a job unsuited for concurrency.

Do not hold JDBC transactions open throughout graceful shutdown. Long jobs require checkpoints/recovery and bounded time limits.

## 15. Signal Delivery and Process Trees: Verify with Tools

A `CMD ["catalina.sh","run"]` line looks right, yet an image might wrap it with a different `ENTRYPOINT`. To know whether signals reach Java, inspect the **image configuration and live process tree** rather than guessing from a Dockerfile snippet.

### 15.1. Docker Inspect, Top, and Logs

~~~bash
# Use on a running staging container.
docker inspect --format '{{.Config.Entrypoint}} {{.Config.Cmd}}' orders-demo
docker inspect --format '{{.Config.StopSignal}}' orders-demo
docker top orders-demo
docker logs --tail 100 orders-demo
~~~

If `docker top` shows `sh -c` as the main process with the JVM as a child, inspect whether the shell wrapper uses `exec` or properly traps/forwards signals. Do not assume `ps` exists inside the image: distroless/minimal images may lack `ps`, `bash`, or `sh`. Use host/runtime tools when needed.

### 15.2. Inspecting PID 1 from Inside (If Image Permits)

~~~bash
# Only use when the image has /bin/sh and tr; minimal images may lack them.
docker exec orders-demo sh -c 'tr "\000" " " </proc/1/cmdline'
~~~

If using `tini` or `--init`, PID 1 shows init with Java as a child: that is valid. If PID 1 is `tail -f`, the container does not directly reflect the Tomcat lifecycle. If PID 1 is Java, verify Java receives signals and exits within the deadline via logs/live tests.

### 15.3. Exit Code and OOM Status

~~~bash
# After the container stops, before removing it.
docker inspect --format '{{.State.ExitCode}}' orders-demo
docker inspect --format '{{.State.OOMKilled}}' orders-demo
docker logs --tail 200 orders-demo
~~~

`137` commonly hints at SIGKILL (including OOMKill or runtime force kill), while `143` is commonly interpreted as SIGTERM under the 128+signal convention. However, **exit codes alone do not distinguish OOMKill from force kill** and do not prove Java executed shutdown hooks; inspect `OOMKilled`, event timelines, and logs. A clean shutdown may return a custom code depending on the launcher/app; record the baseline for your real image.

## 16. Practice: Proving SIGTERM Reaches Java and Tomcat Stops Cleanly

A clean-looking Dockerfile does not prove the signal path works. Test on the **actual image to be deployed**, using production-like stop actions and recording process/lifecycle evidence.

### 16.1. Single-Container Testing

Assuming an image is built containing `orders.war` with HTTP endpoint `/orders/health/live`, in an **authorized test environment**:

~~~bash
# Use a dedicated local tag so you never confuse it with production images.
docker build -t orders-tomcat:signal-lab .

# Omit --rm here so we can inspect after the container exits.
docker run -d --name orders-signal-lab \
  -p 127.0.0.1:8080:8080 \
  orders-tomcat:signal-lab

docker top orders-signal-lab
docker logs --tail 50 orders-signal-lab
curl -i http://127.0.0.1:8080/orders/health/live

# Send stop with up to 45s timeout; observe exit timing.
docker stop --time 45 orders-signal-lab

docker inspect --format '{{.State.ExitCode}}' orders-signal-lab
docker inspect --format '{{.State.OOMKilled}}' orders-signal-lab
docker logs --tail 200 orders-signal-lab

# Remove only the test container created for this exercise.
docker rm orders-signal-lab
~~~

**The endpoint and image above must actually exist in your practice project**; if the WAR lacks `/health/live`, use a pre-designed protected URL rather than inferring liveness from `404`. Never test directly on production Pods/hosts or ports used by live services.

What to check:

1. Does `docker top` show the Tomcat/Java process as PID 1 or a child of an init forwarding signals properly?
2. Did the stop signal reach the JVM, or was the container killed after 45 seconds?
3. Are Context stop, background resource closure, and application shutdown completion logged?
4. Do exit status and `OOMKilled` align with logs/runtime events?
5. Did the container exit when Java exited, or did a shell/`tail` keep it alive?
6. After stopping, did DB connections, message consumers, and file descriptors drop as expected?

### 16.2. Testing In-Flight Requests

In **staging**, create a test endpoint with bounded slow behavior and no real data impact (e.g., `/orders/test/slow` waiting at most 10 seconds). Procedure:

1. Start the container/test instance and wait for readiness.
2. Send a slow request to the test endpoint and track its correlation ID.
3. While the request runs, send `docker stop --time 30` or trigger Kubernetes termination.
4. Observe whether the client receives a complete HTTP response, connection reset, or timeout.
5. Correlate application logs, Tomcat access logs, LB logs, and JVM exit time.
6. Repeat with request durations shorter than, close to, and longer than the graceful deadline.
7. Repeat with mid-flight client disconnects and pending background jobs.

**Realistic expectation is not always request completion.** If a request exceeds the deadline or the client was disconnected by the LB, returning an error/abort and allowing idempotent retry may be the right design. What matters is **bounded, predictable behavior that never corrupts business outcomes**.

### 16.3. Testing a Forced-Kill Scenario

In staging only, test exceeding the termination deadline or sending SIGKILL to a test process to verify crash recovery. Objectives:

- JVM shutdown hooks **do not run** on SIGKILL.
- When the replacement process starts, temp files/orphaned tasks are cleaned up per policy.
- Queue messages are neither lost nor double-processed beyond the business contract.
- Database transactions commit/roll back consistently.
- Client retries are safe and state recovers cleanly.
- Monitoring distinguishes graceful stop from forced termination.

Never deliberately trigger OOM or kill production processes to demonstrate this lesson. Use approved environments and authorization for fault injection.

## 17. Testing on Kubernetes: Rollout, Readiness, and Stop Timeline

Using the `orders-tomcat` Deployment manifest from section 10, a typical staging flow:

~~~bash
# Replace staging and workload with your authorized namespace/name.
kubectl get deployment orders-tomcat -n staging
kubectl get pods -n staging -l app=orders-tomcat

# Only run rollout restart in an authorized environment.
kubectl rollout restart deployment/orders-tomcat -n staging
kubectl rollout status deployment/orders-tomcat -n staging

# Watch Pods/Events over time.
kubectl get pods -n staging -l app=orders-tomcat -w
~~~

In another terminal, generate edge traffic and confirm no `502/503/504` spikes occur. Expected outcome:

- New Pods finish startup and pass readiness before receiving traffic.
- Old Pods enter terminating state and endpoints leave normal routing.
- The Java process receives the stop signal and closes within the deadline.
- No duplicate consumers, resource leaks, or unexpected session loss occur.
- In-flight requests complete or move cleanly to recovery.
- Latency/error SLOs do not degrade significantly during the rolling update.

To inspect logs of a container **that restarted inside the same Pod**, `kubectl logs --previous` helps. Once a Pod is **completely deleted** after rollout, its logs may no longer be retrievable that way; production requires centralized log aggregation rather than relying on vanished Pods.

### 17.1. Recording a Stop Timeline to Spot Delays

A useful timeline records timestamps across sources:

~~~text
T0       Pod receives deletionTimestamp / rollout scale-down
T0 + Δ1  Ingress/LB stops selecting endpoint for new requests
T0 + Δ2  preStop hook completes (if used)
T0 + Δ3  Java receives SIGTERM / begins Context shutdown
T0 + Δ4  Last request completes or aborts intentionally
T0 + Δ5  Background jobs/DB/HTTP clients closed
T0 + Δ6  JVM process exits
Deadline  Kubernetes/container runtime force-kills if still running
~~~

`Δ1...Δ6` are intervals that **must be measured**, not standard constants. If logs only say "Pod terminated" without showing when Java started shutting down, you cannot tell whether signals failed to arrive, the app blocked, or the deadline was too short. Add timestamped logs/metrics/event tracing within security policy.

### 17.2. Testing Rolling Updates Under Active Traffic

A solid test covers at least:

- **Normal HTTP requests:** steady RPS, checking 5xx/latency/connection resets.
- **Slow HTTP requests:** bounded deadline with busy backend workers.
- **WebSockets/SSE:** verifying reconnect when the old Pod closes.
- **Sessions:** confirming login/session continuity per sticky/external store policy.
- **Async work:** running jobs with open request contexts/transactions.
- **Unavailable dependency:** database or broker failing in test—the app still exits within deadline.
- **Multi-Pod scale-down:** avoiding dropping all endpoints before new Pods are ready.

Use findings to tune `preStop`, readiness, `terminationGracePeriodSeconds`, Boot graceful timeout, and ingress draining settings. Never blindly copy a sleep duration from another project.

## 18. Diagnosis: Why Did the Container Fail to Stop Properly?

| Symptom | Possible cause | Evidence to inspect | Fix |
|---|---|---|---|
| `docker stop` waits until deadline then kills | PID 1 doesn't forward SIGTERM or Java shutdown blocked | `docker top`, logs, thread dump | Fix `exec` wrapper; add task/I/O deadlines |
| Container stays Up after JVM dies | Shell/`tail` keeps main process alive | Process tree, image CMD | Drop `tail -f` workaround; run foreground |
| Container exits right after startup | Uses `catalina.sh start` then script exits | CMD/ENTRYPOINT and container logs | Use `catalina.sh run` |
| SIGTERM logged yet Pod gets SIGKILL | Cleanup exceeds grace, `preStop` ate budget | Timeline, per-resource timeouts | Shorten/bound shutdown, tune grace with data |
| Exit code indicates kill and `OOMKilled=true` | JVM/cgroup memory exhaustion | Container metrics, kernel/runtime events | Fix memory budgets/heap/native buffers |
| Kubernetes `502/503` during rollout | LB propagation, readiness, drain, or Connector stopped early | Ingress status, EndpointSlices, app logs | Align endpoint removal and graceful stop |
| Pods restart repeatedly when DB is down | Liveness check depends on shared DB | Probe configs, kubelet events | Separate liveness and readiness |
| App stops only via `catalina.sh stop` | Script stop path differs from signal/JVM lifecycle | Tomcat version/config, process tree | Define SIGTERM contract and test |
| Client sees connection reset on upload | Body/stream incomplete, short deadline | Proxy/Connector logs, request timing | Size/timeouts, idempotent retry, chunking |
| WebSocket clients reconnect simultaneously | Node drain severs long connections | Connection stats, reconnect rate | Backoff/jitter, protocol resume |
| Queue messages double-processed | Old consumer didn't stop/ack cleanly | Broker events, version logs | Consumer lifecycle + idempotency |
| No shutdown logs visible | Signal never reached JVM, SIGKILL, or logging flush failed | PID tree, stop events, stdout/file logs | Fix signal forwarding and log collection |
| JVM exits slowly due to non-daemon threads | SDK threads/sockets not shut down | Thread dumps, resource inventory | Close SDKs, `awaitTermination` with deadline |
| Health 200 yet app fails user traffic | Measuring liveness only, wrong readiness/service routing | Probe URL, LB, metrics | Design readiness + synthetic checks |
| Shutdown hook runs twice or errors | Framework and custom hook fight over ownership | Stack/exception logs, lifecycle code | Single resource owner; idempotent cleanup |

### 18.1. Symptom: "Received SIGTERM Yet Still Failed to Exit"

If Java logs shutdown start but stays alive until kill:

1. Locate surviving threads via controlled thread dumps, checking stacks and thread names.
2. Check if DB/HTTP client I/O has timeouts; check whether SDK `close()` blocks indefinitely.
3. Inspect Servlet async tasks, blocking uploads, WebSockets, schedulers, or message consumers.
4. Distinguish tasks **doing valid work** under too short a deadline from deadlocked/leaked tasks.
5. Ensure shutdown hooks do not block forever waiting on a condition signaled only by already-stopped threads.
6. Fix code/lifecycle first; only raise termination grace if business needs and capacity calculations permit.

Never set `terminationGracePeriodSeconds` to hours just to appease an unbounded background worker. A node that cannot be drained during an incident hurts cluster-wide availability.

### 18.2. Symptom: "Shutdown Logs Clean Yet Requests Still Fail"

If Java stopped cleanly while the edge still returns `502`/`503` during rollouts, the cause may lie **outside the application**:

- Ingress/LB still holds connections to the old Pod.
- Readiness endpoint flipped too late or had not propagated.
- Client retries are unconfigured or endpoints lack idempotency.
- Infrastructure lacked ready replicas during rollout.
- Heavy health checks caused backend flapping or overly aggressive scale-down.

Correlate request IDs, LB target states, readiness/EndpointSlice events, and the app shutdown timeline. Never see one "Tomcat stopped" log line and assume the deployment is safe.

## 19. Security and Correctness When Stopping Processes

A proper foreground setup can still be insecure if other controls are overlooked.

### 19.1. Running Without Root Privileges

- Use approved UID/GID; keep code/secret files read-only.
- Mount writable directories only for Tomcat `temp/`, `work/`, logs, and upload staging.
- Never `chmod 777` all of `CATALINA_HOME` or expose the Docker socket to containers.
- Use restricted service accounts/NetworkPolicy and drop Linux capabilities.
- Verify volume mounts match the non-root UID ownership.
- Never expose Tomcat shutdown port, Manager, or JMX publicly for stop control.

### 19.2. Do Not Leak Secrets in Shutdown Logs

Shutdown code and health endpoints must not print full environments, request headers, Authorization tokens, DB passwords, or session IDs for "debugging". Heap/thread dumps may contain user data and secrets; collect only with authorization, store securely, and enforce retention.

### 19.3. Shutdown Does Not Mean Every Side Effect Completed

If a client misses a response because the node was killed, a transaction may have **already committed in the database**. Retrying without idempotency can create duplicate records or double charges. Therefore:

- Define clear transaction boundaries and business request idempotency keys.
- Design bounded retries/backoff; retry unsafe methods only under an idempotency contract.
- Use durable messaging/outbox/job checkpoints for work that must survive restarts.
- Separate HTTP connection state from business commit state.
- Maintain reconciliation and side-effect auditing for forced stops.

In environments with autoscaling, node drains, rolling updates, OOMs, or host failures, abrupt stops are **routine events**, never impossible edge cases.

## 20. Production Scenario: `tail -f` Prevents Restart Policy from Detecting Crashes

Suppose a team packages a WAR and uses:

~~~dockerfile
CMD ["sh", "-c", "catalina.sh start && tail -f /usr/local/tomcat/logs/catalina.out"]
~~~

During a load spike, the Tomcat JVM hits OOM and exits. `tail` keeps running, Docker reports the container "Up", while health endpoints stop answering and the ingress starts logging `502`.

Investigation:

1. `docker top` shows PID 1 is shell/`tail`; the JVM is gone.
2. `docker logs` lacks clear shutdown details and the container exit code never changed.
3. The restart policy never triggered because the main process never exited.
4. Operators had to restart manually, temporarily restoring service.

**Fix:** switch to foreground `CMD ["catalina.sh","run"]` with a signal-forwarding entrypoint, add realistic liveness/readiness probes, manage JVM/container memory, and test OOM/crashes in staging. Never keep a `tail` process pretending the container is "healthy".

**Post-fix verification:** JVM exit causes container exit; logs are collected; restart behavior follows policy; user impact drops and alerts catch failures early. Still fix the underlying OOM cause rather than merely changing `CMD`.

## 21. Production Scenario: Kubernetes Rollout Cuts Requests at 30 Seconds

Suppose a Spring Boot + embedded Tomcat service runs export jobs taking up to 45 seconds. The Pod specifies:

~~~yaml
terminationGracePeriodSeconds: 30
~~~

While:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=60s
~~~

On rollout, the Pod receives the stop signal and Boot begins waiting for active requests. However, around 30 seconds from termination start (including any preStop), kubelet/runtime forcefully kills the process. Some clients receive truncated responses while exports are mid-write to temp files.

**The solution goes beyond increasing one number:**

1. Measure the request duration distribution and evaluate whether 45-second exports belong on a synchronous endpoint.
2. For long processing, move to asynchronous export jobs with durable state, returning a job ID for polling/downloading later.
3. If synchronous remains required, align graceful deadline, Pod grace, and LB draining **together**, leaving margin.
4. Clean up/quarantine temporary files and ensure jobs are not duplicated after restart.
5. Verify readiness, ingress target removal, in-flight requests, and client retry strategy.
6. Load-test rollouts in staging, measuring error ratio/p99 and verifying exported file completeness.
7. Maintain canary/rollback if request termination degrades.

A 45-second HTTP request running on a draining node can complete if deadlines and infrastructure permit; for anything longer, durable async architectures scale much better.

## 22. Pre-Production Checklist for Tomcat Containers

### A. Process and Startup

- [ ] Main command is `catalina.sh run` or `java -jar`, not `startup.sh`/`catalina.sh start` followed by `tail`.
- [ ] Verified actual PID 1/child processes using runtime tools, not just by reading the Dockerfile.
- [ ] Wrapper scripts use `exec` or a verified init/supervisor that forwards signals and reaps children.
- [ ] No `nohup`/background daemons accidentally masking a dead Java process.
- [ ] Image uses a reviewed version/digest and passed vulnerability scans before release.
- [ ] Ports, bind addresses, non-root permissions, and temp/log directories configured properly.

### B. Signals and Deadlines

- [ ] Effective stop signal verified (usually SIGTERM on Linux).
- [ ] Verified JVM/Tomcat receives the signal and runs shutdown lifecycle hooks.
- [ ] Docker/Compose stop grace or Kubernetes termination grace matches measured timings.
- [ ] If `preStop` is used, measured its impact on the shared budget and endpoint propagation.
- [ ] App-owned tasks/SDKs/HTTP/JDBC clients clean up within finite timeouts.
- [ ] No reliance on shutdown hooks during SIGKILL/OOMKill or power loss.

### C. Readiness and Draining

- [ ] Startup, liveness, and readiness probes have accurate endpoints and clear semantics.
- [ ] Liveness does not restart the entire fleet on transient shared dependency glitches.
- [ ] LB/Ingress/EndpointSlice propagation and existing keep-alive connections tested during rollouts.
- [ ] In-flight requests have proper deadlines, retries, and idempotency contracts.
- [ ] WebSockets/SSE support reconnect/resume/backoff without waiting indefinitely.
- [ ] Stateful sessions follow an HA architecture rather than assuming old nodes stay up.
- [ ] Background message consumers stop taking new work upon draining.

### D. Monitoring and Verification

- [ ] Startup/shutdown logs include timestamps, build ID, and instance metadata.
- [ ] Container exit codes, `OOMKilled`, restarts, and Kubernetes termination events are monitored.
- [ ] Edge HTTP error/latency SLIs, Tomcat worker/connection metrics, and JVM memory/GC tracked.
- [ ] Tested `docker stop`, rollouts, and slow requests in staging with clear PASS/FAIL criteria.
- [ ] Tested forced termination/fault injection in authorized environments to verify recovery.
- [ ] Logs/JFR/thread dumps protect secrets and obey retention rules.
- [ ] Canary/rollback plan and runbooks exist for unforwarded SIGTERM, stop timeouts, and forced kills.
- [ ] Post-rollout verification checks real business outcomes and user-facing SLOs, not just Pod status "Running".

## Conclusion

**Running Tomcat in the foreground is foundational for container runtimes to manage the Java process lifecycle accurately.** For standalone Tomcat, typically use `catalina.sh run`; for Tomcat embedded in Spring Boot or executable JARs, use `java -jar`. Avoid `startup.sh`, `catalina.sh start` paired with `tail -f`, and shell wrappers that omit `exec` or drop signals.

In Linux containers, **PID 1** receives the stop signal; Docker/Kubernetes normally send **SIGTERM** and escalate to **SIGKILL** if the grace period expires. For graceful shutdown to truly pay off, align the **Tomcat/Boot shutdown lifecycle**, readiness/endpoint draining, termination deadlines, HTTP in-flight handling, session/WebSocket strategies, and cleanup of SDKs/background jobs. No single setting guarantees zero dropped requests when a node disappears.

A production-ready system proves through testing that **signals reach the JVM, processes exit within deadlines, unexpected side effects are prevented, and user traffic recovers safely after rollouts or crashes**. That is the goal of foreground execution and proper stop-signal forwarding in Apache Tomcat containers.
