# Packaging Java Services: Runtime Environment, Memory, and Stop Signals

Packaging a Java service into Docker takes more than dropping a `.jar` into an image and running `java -jar`. An image can build cleanly yet fail in production because **the JVM does not see accurate RAM limits**, **the Java process never receives `SIGTERM`**, **requests fail to drain before `SIGKILL`**, or the runtime image lacks CA certificates, native libraries, or writable temp directory permissions.

Three questions decide the quality of a Java container:

1. **Runtime environment:** Do we need a JDK to compile or only a JRE/custom runtime to execute? Are the JAR, Java version, CPU architecture, CA certificates, and user permissions aligned?
2. **Memory:** Docker constrains the memory of **the entire container**, whereas `-Xmx` and `-XX:MaxRAMPercentage` tune primarily the **Java heap**. Where does the rest of the JVM's native memory come from?
3. **Stopping the app:** When Docker sends `SIGTERM`, does Java receive the signal directly? Do shutdown hooks, active connections, thread pools, and `stop_grace_period` work together for a safe stop?

This lesson belongs to the **Application Containerization** chapter of the Docker module, linking Dockerfiles, multi-stage builds, Docker Engine, cgroups, port publishing, Compose, and operational security. You will build a **complete Java 21 HTTP service using only the standard library**, compile it into a JAR inside Docker, inspect RAM limits, and practice stopping a container with in-flight requests.

> **Lab scope:** Docker Engine / Docker Desktop running Linux containers; Bash shell with Docker CLI. Examples select `eclipse-temurin:21-jdk-jammy` and `eclipse-temurin:21-jre-jammy` to match major Java versions. Operate strictly on images/containers prefixed with `java-lab-`. Neither Maven, Gradle, nor private registry accounts are required for this self-contained lab.

## 1. Build and Runtime Model for Java Applications

In the Java ecosystem, source code is compiled by the **JDK** into bytecode (`.class`), then packaged into a JAR/WAR or equivalent artifact. To **run** the app, you need a JVM plus the modules and runtime libraries used by your bytecode and dependencies.

```mermaid
flowchart LR
    SRC["Java source<br/>.java + dependencies"] --> B["Build stage<br/>JDK 21, compiler, jar tool"]
    B --> TEST["Compile, test,<br/>package artifact"]
    TEST --> JAR["service.jar<br/>bytecode and resources"]
    JAR --> RT["Runtime stage<br/>JRE 21 + CA + OS libs"]
    RT --> APP["java -jar /app/service.jar<br/>container process"]
    APP --> OBS["Logs, health, metrics,<br/>SIGTERM and shutdown"]
```

Key boundary: **build-time dependencies** (compiler, Maven/Gradle, test tools, caches) do not belong in the final image. Docker multi-stage builds let you `COPY --from=build` only the runnable artifact into the runtime stage, shrinking attack surface and download size.

### 1.1. How Do JDK, JRE, and Custom Runtimes Differ?

| Environment Type | Contents | When to Use |
| --- | --- | --- |
| JDK image | JVM, `javac` compiler, `jar`, dev/diagnostic tools | Compile, test, and intentional debug stages |
| JRE image | JVM and runtime libraries to execute apps; do not assume compiler/full JDK tools exist | Final runtime for most compatible JARs |
| `jlink` custom runtime | Only the Java modules needed by the app | Smaller images after analyzing module dependencies and testing thoroughly |
| Native executable | Ahead-of-time compiled binary via supported tooling | Different startup/heap/GC characteristics from standard JVM; outside lab scope |

**Matching major Java versions alone is not enough:** check bytecode targets, native libraries, and `linux/amd64` vs. `linux/arm64`. Bytecode compiled for Java 21 cannot run on Java 17 (producing `UnsupportedClassVersionError`). Never use unpinned `latest` tags in production pipelines.

### 1.2. Why Avoid Shipping the Full Build Environment?

Shipping the JDK, Maven caches, source code, test reports, and dependency-fetch credentials bloats images and increases information-disclosure risk. Multi-stage builds **transfer only the runtime artifact**. Still, builder caches, build logs, and registries require access controls; never bake private tokens into `ARG`, `ENV`, or Dockerfile layers.

## 2. Requirements for a Well-Built Java Docker Image

| Area | Criterion |
| --- | --- |
| Runtime | Base image with matching Java version/OS/architecture, required modules, and CA trust store |
| Artifact | Built and tested JAR; explicit launch path without ambiguous wildcards |
| Permissions | Run as a **non-root user**, granting writes strictly where needed |
| Process | Java receives signals: use JSON/exec-form `ENTRYPOINT`, avoiding intermediate shells |
| Memory | Docker memory limit and JVM heap + native memory measured and tuned together |
| Startup/health | Listen on the right interface; add appropriate readiness/health probes |
| Shutdown | `SIGTERM` → stop accepting new work → drain in-flight work → exit before `SIGKILL` |
| Logs | Stream to stdout/stderr for Docker logging driver; avoid relying on temp files for critical logs |
| Supply chain | Patched base images, dependency audits, SBOM/provenance per workflow, digest pinning on release |
| Operations | Test `docker stop`, restarts, OOMs, resource constraints, Compose, and rollbacks |

**Important:** `EXPOSE` only documents port metadata. It **does not make Java listen on an interface** and **does not publish ports to the host**. Inside containers, servers normally bind `0.0.0.0` (or the target interface) so peers on Docker networks can connect.

## 3. Lab Project: A Small Java HTTP Service with Graceful Shutdown

We will write `GracefulServer` using the **Java standard library (`java.base`)**. It serves `/health` and `/slow` over `ServerSocket`, processes requests on a thread pool, registers a shutdown hook, and stops accepting connections when the JVM receives a stop signal.

**Technical scope note:** This HTTP parser is deliberately minimal for learning: GET only, without full HTTP/1.1 compliance, TLS, request bodies, keep-alive, backpressure, or security hardening. Production services must use proven servers/frameworks such as Spring Boot, Jetty, Undertow, Netty, or full HTTP servers.

### 3.1. Create `GracefulServer.java`

In **a new directory dedicated to this lab**, create `GracefulServer.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class GracefulServer {
    private static final AtomicBoolean ACCEPTING = new AtomicBoolean(true);
    private static final ExecutorService WORKERS =
        Executors.newFixedThreadPool(4);

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
            System.getenv().getOrDefault("APP_PORT", "8080"));
        try (ServerSocket listener = new ServerSocket()) {
            listener.bind(new InetSocketAddress("0.0.0.0", port));

            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                System.out.println("shutdown requested: stop accepting");
                ACCEPTING.set(false);
                try {
                    listener.close();
                } catch (IOException ignored) {
                    // Closing an already closed socket is harmless here.
                }

                WORKERS.shutdown();
                try {
                    if (!WORKERS.awaitTermination(8, TimeUnit.SECONDS)) {
                        System.out.println("drain timeout: interrupt workers");
                        WORKERS.shutdownNow();
                    }
                } catch (InterruptedException interrupted) {
                    WORKERS.shutdownNow();
                    Thread.currentThread().interrupt();
                }
                System.out.println("shutdown hook complete");
            }, "graceful-shutdown"));

            System.out.println("ready: http://0.0.0.0:" + port);
            while (ACCEPTING.get()) {
                try {
                    Socket client = listener.accept();
                    try {
                        WORKERS.execute(() -> handle(client));
                    } catch (RejectedExecutionException rejected) {
                        client.close();
                    }
                } catch (SocketException closed) {
                    if (ACCEPTING.get()) {
                        throw closed;
                    }
                }
            }
        } finally {
            // Unexpected main-loop failure should not strand worker threads.
            if (ACCEPTING.get()) {
                WORKERS.shutdownNow();
            }
        }
    }

    private static void handle(Socket socket) {
        try (socket) {
            socket.setSoTimeout(3000);
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.US_ASCII));
            String request = in.readLine();
            if (request == null) {
                return;
            }
            String line;
            while ((line = in.readLine()) != null && !line.isEmpty()) {
                // Discard headers in this deliberately small demo.
            }

            int code = 200;
            String body = "ok\n";
            if (request.startsWith("GET /slow ")) {
                Thread.sleep(4000);
                body = "slow-work-complete\n";
            } else if (!request.startsWith("GET /health ")
                    && !request.startsWith("GET / ")) {
                code = 404;
                body = "not-found\n";
            }

            byte[] payload = body.getBytes(StandardCharsets.UTF_8);
            String head = "HTTP/1.1 " + code
                + (code == 200 ? " OK" : " Not Found") + "\r\n"
                + "Content-Type: text/plain; charset=utf-8\r\n"
                + "Content-Length: " + payload.length + "\r\n"
                + "Connection: close\r\n\r\n";
            OutputStream out = socket.getOutputStream();
            out.write(head.getBytes(StandardCharsets.US_ASCII));
            out.write(payload);
            out.flush();
            System.out.println("served: " + request);
        } catch (Exception error) {
            System.err.println("request failed: " + error);
        }
    }
}
```

**Code walkthrough:**

- `ServerSocket` binds `0.0.0.0` so the service accepts traffic over the container network.
- `ExecutorService` dispatches requests onto worker threads; `/slow` intentionally sleeps ~4 seconds to simulate an in-flight request.
- `addShutdownHook` runs when the JVM begins shutting down, **stopping new accepts**, closing the listener, and waiting up to **8 seconds** for workers to finish.
- Shutdown hooks run on normal shutdown or `SIGTERM` where supported. **`SIGKILL` skips hooks**, and kernel OOM kills also interrupt work abruptly.
- Simple `newFixedThreadPool` uses an unbounded queue; **never copy this demo's load handling to production**. Production needs bounded queues/concurrency, request timeouts, overload protection, and framework-managed graceful draining.

### 3.2. `.dockerignore` Keeps Clutter Out of the Build Context

Create `.dockerignore` **in your lab directory** with illustrative rules:

```dockerignore
.git
.idea
.vscode
target/
build/
*.log
*.hprof
.env
```

`.dockerignore` prevents unnecessary files from entering the build context. It **does not** replace secret scanning in source/CI or guarantee filtering all credentials; use BuildKit secret or SSH mounts when builds genuinely require authentication.

## 4. Multi-Stage Dockerfile: JDK to Build, JRE to Run

Create `Dockerfile` alongside `GracefulServer.java`:

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

COPY GracefulServer.java ./
RUN mkdir -p /workspace/classes /out \
    && javac -d /workspace/classes GracefulServer.java \
    && jar --create --file /out/service.jar \
           --main-class GracefulServer \
           -C /workspace/classes .

FROM eclipse-temurin:21-jre-jammy AS runtime
WORKDIR /app
COPY --from=build /out/service.jar /app/service.jar

# Fixed UID/GID; root is unnecessary for HTTP on port 8080.
USER 10001:10001

# Metadata only; docker run -p publishes the host port.
EXPOSE 8080/tcp
STOPSIGNAL SIGTERM

# Java runs directly as main container process; avoid an intermediate shell.
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=65.0", "-XX:+ExitOnOutOfMemoryError", "-jar", "/app/service.jar"]
```

**Key lines explained:**

| Setting | Effect | Remember |
| --- | --- | --- |
| `FROM ...:21-jdk-jammy AS build` | Provides `javac` and `jar` | Builds the artifact; not shipped |
| `jar --main-class GracefulServer` | Writes `Main-Class` into manifest | Lets `java -jar` launch directly |
| `FROM ...:21-jre-jammy` | Final image has Java 21 runtime | Does not assume compiler or debug tools exist |
| `COPY --from=build` | Transfers only the JAR to runtime | Keeps source and compiler out of final image |
| `USER 10001:10001` | Runs as non-root UID/GID | App must be able to read JAR and write needed paths |
| `-XX:MaxRAMPercentage=65.0` | Guides max heap sizing from JVM-visible memory | **Does not cap total RSS at 65%** |
| `-XX:+ExitOnOutOfMemoryError` | Exits JVM on Java OOME | Does not stop kernel OOM kills; needs monitoring/restart policy |
| `STOPSIGNAL SIGTERM` | Declares expected stop signal | Does not replace shutdown hooks or app cleanup |
| `ENTRYPOINT ["java", ...]` | Exec form, no wrapper shell | Lets Java receive signals directly |

**Why JRE 21?** Both build and runtime use Java major version 21 to avoid bytecode version mismatches. These tags are **examples** that update over time. In production, manage Java/OS patching, verify multi-architecture manifests, and **pin approved digests** for reproducible builds—while avoiding pinning an unpatched digest forever.

### 4.1. Verifying Artifacts Means More Than a Green Build

This Dockerfile packages compiled classes into a JAR with a manifest `Main-Class`, needing no Maven since there are no external libraries. Spring Boot projects differ: Maven/Gradle produce executable fat or layered JARs bundling dependencies via dedicated plugins; never replace Spring Boot's packaging plugin with plain `jar` and drop dependencies.

## 5. Build, Run Container, and Inspect the Java Environment

From the directory holding the three lab files:

```bash
docker build -t java-lab-service:1 .

docker run -d --name java-lab-service \
  --memory=512m --cpus=1 \
  --stop-timeout=15 \
  -p 127.0.0.1:18088:8080 \
  java-lab-service:1

docker ps --filter name=java-lab-service
docker logs java-lab-service
curl --max-time 5 http://127.0.0.1:18088/health
```

Expected endpoint response:

```text
ok
```

`--memory=512m` sets a container hard memory limit (where supported); `--cpus=1` sets CPU budget; `--stop-timeout=15` sets the graceful stop window before forced termination. Host port `18088` binds **loopback only** for lab safety, while inside the container the app listens on `8080`.

### 5.1. Inspect JVM, UID, and PID 1

```bash
docker exec java-lab-service java -version
docker exec java-lab-service id
docker exec java-lab-service sh -c 'cat /proc/1/comm'
docker inspect --format '{{json .Config.Entrypoint}}' java-lab-service
docker inspect --format 'memory={{.HostConfig.Memory}} cpus={{.HostConfig.NanoCpus}}' java-lab-service
```

Expected: Java 21 in the final image; UID/GID `10001`; PID 1 command name `java` without an init wrapper; `.Config.Entrypoint` as a JSON array starting with `java`. CPU and memory appear in Docker API units (bytes and nanocpus).

**No shell is needed to run the app**, though this Ubuntu/Jammy image happens to include one for inspection. If switching to distroless or `scratch`, `docker exec ... sh` will fail—not because the JVM is broken.

### 5.2. What Else Does a Java Runtime Need?

Depending on your app, verify:

- **CA trust store and TLS:** HTTPS clients need valid certificates/truststores; never disable certificate verification to bypass errors.
- **Timezone/locale/charset:** Standardize timestamp storage (usually UTC), UTF-8 encoding, and display timezones.
- **Native dependencies:** JNI, font packages, OpenSSL/native transports, and image libraries can depend on Linux distro, glibc vs. musl, and CPU architecture.
- **Writable directories:** JVM/frameworks may write to `/tmp`, heap dump paths, caches, or uploads; the non-root user must have permissions on each.
- **Signals & PID 1:** When using shell wrappers, supervisors, or `init: true`, verify signal forwarding and reaping rather than assuming Java is always PID 1 in every deployment.

## 6. Docker Memory Limit Is Not Java Heap Limit

**Docker caps cgroup memory for the entire workload**, covering every memory region the JVM allocates. `-Xmx` and `-XX:MaxRAMPercentage` govern primarily the **Java heap**. A heap smaller than the Docker limit does not prove the container cannot OOM.

```mermaid
flowchart TB
    C["Container memory hard limit<br/>e.g. 512 MiB"] --> H["Java heap<br/>-Xmx or MaxRAMPercentage"]
    C --> M["Metaspace + class metadata"]
    C --> T["Thread stacks"]
    C --> N["Code cache / JIT / GC native structures"]
    C --> D["Direct buffers / JNI / native libraries"]
    C --> F["Page cache, tmpfs, auxiliary processes..."]
    H --> G["Combined memory / cgroup accounting<br/>can hit limit before heap fills"]
    M --> G
    T --> G
    N --> G
    D --> G
    F --> G
    G --> O["Memory pressure / kernel OOM kill<br/>if unreclaimable"]
```

| Region / Concept | Flag / Measurement | Why It Matters |
| --- | --- | --- |
| Java heap | `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage` | Object allocations, GC |
| Metaspace | `-XX:MaxMetaspaceSize` when warranted | Class metadata, classloaders, frameworks/plugins |
| Thread stacks | `-Xss`, thread count | High thread counts consume substantial native memory |
| Direct buffers | `-XX:MaxDirectMemorySize`, NIO/Netty libs | Off-heap memory outside the heap budget |
| Code cache & GC structures | JVM tuning and profiling | JIT, compilers, and GC require native memory |
| JNI/native libraries | OS/native allocations | Invisible in Java heap dumps |
| OS/container cache | Cgroup metrics, RSS, page cache | Accounting can differ from `docker stats` column |
| Tmpfs/log buffers | Tmpfs, cgroup, logging limits | Also charged to container memory |

**Heap dumps** capture heap objects, not a full map of native allocations. When the Linux kernel kills a process for cgroup OOM, the JVM may get **no chance to write a heap dump or run shutdown hooks**.

### 6.1. Cgroup-Aware JVM

Modern OpenJDK/HotSpot (including Java 21) **enables `-XX:+UseContainerSupport` by default** on Linux so the JVM detects container memory and CPU limits where supported. You do not add this flag to "turn on Docker" in Java 21; what matters is **verifying the JVM actually sees the expected limits**.

Check in your target image/runtime:

```bash
docker run --rm --memory=512m \
  eclipse-temurin:21-jre-jammy \
  java -XX:MaxRAMPercentage=65.0 -XshowSettings:vm -version

docker run --rm --memory=512m \
  eclipse-temurin:21-jre-jammy \
  java -XX:MaxRAMPercentage=65.0 \
  -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'MaxHeapSize|MaxRAMPercentage|UseContainerSupport'
```

`-XshowSettings:vm` prints **Max. Heap Size (Estimated)**. `-XX:+PrintFlagsFinal` prints effective JVM flag values. Never generalize a single number across every JDK, architecture, or heap mode; measure on **your exact image and production memory limit**.

### 6.2. Preliminary RAM Budgeting Formula

Suppose a container has a `512 MiB` limit and `-XX:MaxRAMPercentage=65.0`:

```text
Container memory limit (example): 512 MiB
Estimated Java maximum heap:      512 × 65% = 332.8 MiB
Theoretical headroom:             512 − 332.8 = 179.2 MiB

Headroom is NOT reserved or guaranteed exclusively for native memory.
```

This is a **rough budgeting estimate**, not measured JVM telemetry. JVM sizing also reflects ergonomics, small-heap heuristics, OS/parent cgroup limits, library allocations, and load. **65% is an illustrative value, not a fixed recommendation** for every service.

If an app spawns many threads or uses heavy Metaspace, direct buffers, or JNI, native usage can exceed the remaining headroom. Setting `-Xmx=480m` inside a `512m` container almost invites a cgroup OOM kill before the JVM ever throws `Java heap space`.

### 6.3. `Xmx`, `Xms`, and `MaxRAMPercentage`

| Setting | Meaning | When to Use |
| --- | --- | --- |
| Neither `-Xmx` nor percentage | JVM chooses via ergonomics/container-aware memory | Initial testing, paired with live monitoring |
| `-Xmx384m` | Absolute max heap ~384 MiB | Explicit heap control per container size |
| `-Xms128m` | Initial/minimum heap size | Balancing startup and memory footprint |
| `-XX:MaxRAMPercentage=65.0` | Max heap as % of JVM-detected memory | Multi-tier sizing once native headroom is measured |
| `-XX:InitialRAMPercentage=...` | Initial heap as % of memory | When not overridden by `-Xms` |
| `-XX:ActiveProcessorCount=2` | Overrides CPU count for JVM ergonomics | Constraining pool/GC threads per benchmarks |

Setting an explicit `-Xmx` **overrides `MaxRAMPercentage`**. Never set both assuming the JVM picks the smaller one under some unverified rule. Likewise, `-Xms` overrides `InitialRAMPercentage`.

**Memory limit ≠ reservation:** `--memory=512m` is a hard cap; `--memory-reservation` is a soft threshold under memory contention. `--memory-swap` governs combined RAM+swap via Docker flags depending on kernel/host swap; never rely on swap as RAM for latency-sensitive APIs.

## 7. Observing RAM, GC, and Why Containers Get Killed

### 7.1. Metrics to Cross-Check

```bash
docker stats --no-stream java-lab-service

docker inspect --format \
  'memory={{.HostConfig.Memory}} oom={{.State.OOMKilled}} exit={{.State.ExitCode}}' \
  java-lab-service

docker logs --tail 100 java-lab-service
```

On Linux cgroup v2, inspect **if these files exist**:

```bash
docker exec java-lab-service sh -c '
  for f in memory.max memory.current memory.peak memory.events; do
    if [ -r "/sys/fs/cgroup/$f" ]; then
      echo "--- $f"; cat "/sys/fs/cgroup/$f"
    fi
  done'
```

Cgroup v1 uses different paths; Docker Desktop uses a Linux VM; rootless/parent cgroups can restrict controllers. Absence of `memory.peak` does not mean "Docker isn't limiting memory."

`docker stats` gives an overview yet **does not replace JVM heap/GC metrics**. Docker's reported memory column on Linux adjusts for page cache; `memory.current`, RSS, and heap used measure different quantities.

### 7.2. Enabling JVM Diagnostic Logs in Test Environments

Reference flags when needed:

```bash
# Container lab example without starting the HTTP server.
docker run --rm --memory=512m \
  eclipse-temurin:21-jre-jammy \
  java -Xlog:os+container=info -Xlog:gc*=info -version
```

In real apps, tune `-Xlog:gc*:stdout:time,uptime,level,tags` (syntax varies by Java version) to emit GC logs without needing writable files. Before enabling Java Flight Recorder (JFR) or Native Memory Tracking (NMT), evaluate overhead, permissions, and artifact storage.

**Native Memory Tracking (NMT)** helps break down HotSpot native regions:

```text
-XX:NativeMemoryTracking=summary
```

Remember `jcmd` usually ships in the **JDK**, not minimal JRE runtime images. Use approved debug images/tooling in the matching namespace rather than shipping JDK compilers into all production images.

### 7.3. Distinguishing Java OOME from Kernel OOM Kill

| Scenario | Typical Signal | Action |
| --- | --- | --- |
| Java heap exhausted | `OutOfMemoryError: Java heap space`, JVM logs/exceptions | Heap profiling, leak hunting, GC, sizing vs. load |
| Direct buffer / native failure | `OutOfMemoryError: Direct buffer memory` or native alloc error | Analyze NIO/Netty/JNI/off-heap allocations |
| Thread stack / native memory | Cannot spawn threads, native OOME, or resource error | Check thread count, `-Xss`, ulimit/pids |
| Kernel cgroup OOM kill | Container exits `137`, `OOMKilled=true`, `memory.events` OOM count | Check memory events/host logs; audit **total** RSS/native/heap |
| Killed via `docker kill` / `SIGKILL` | Can also exit `137` | Never conclude OOM from exit `137` alone |
| JVM with `ExitOnOutOfMemoryError` | JVM exits on Java OOME | Restart policy revives container, does not fix memory leak |

**Never use `--oom-kill-disable` or blindly raise `-Xmx` to "cure" every OOM.** Measure working set, peak memory, native allocations, CPU/GC pressure, and concurrency. Never run OOM-inducing stress tests on shared hosts or CI runners.

## 8. Stop Signals: From `docker stop` to Java Shutdown Hooks

When you run `docker stop` or `docker compose stop`, Docker sends a stop signal to the container process (default `SIGTERM`, configurable via `STOPSIGNAL`/`stop_signal`). After a grace period, if the container has not exited, Docker can send **`SIGKILL`** to terminate it forcibly.

```mermaid
sequenceDiagram
    actor O as Operator
    participant D as Docker Engine
    participant J as Java PID 1
    participant H as Java shutdown hook
    participant W as Worker threads
    O->>D: docker stop --time 15
    D->>J: SIGTERM
    J->>H: JVM begins shutdown
    H->>J: Close ServerSocket<br/>stop accepting requests
    H->>W: ExecutorService.shutdown()
    W-->>H: Finish in-flight requests
    H-->>J: Hook finishes before deadline
    J-->>D: Process exits
    alt Exceeds timeout or hangs
      D->>J: SIGKILL (hooks do not run)
    end
```

**Graceful shutdown** takes both sides working properly: Docker must grant enough grace time, and the app must actively drain and exit. Raising `stop_grace_period` alone accomplishes nothing if the app ignores signals or never receives them.

### 8.1. Why Does PID 1 Matter?

Inside a container, the main process at **PID 1 of its PID namespace** has special signal and zombie-reaping behavior. In a Dockerfile:

```dockerfile
# RECOMMENDED: exec form, Java runs directly.
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Compared with:

```dockerfile
# ERROR-PRONE: shell form inserts /bin/sh -c in between.
ENTRYPOINT java -jar /app/service.jar
```

With shell form, the shell can become PID 1 and **fail to forward `SIGTERM`** cleanly to the child Java process, leaving Docker to wait out the timeout and kill it. Similarly, in an entrypoint script:

```sh
#!/bin/sh
set -e
# Minimal setup, then replace the shell with Java.
exec java -jar /app/service.jar
```

`exec` replaces the shell with Java in the **same process**, so Java receives signals directly. If using an init wrapper (`docker run --init` or Compose `init: true`), init becomes PID 1 to forward signals and reap zombies; that is also valid when verified in your setup.

### 8.2. `STOPSIGNAL`, Stop Timeout, and Shutdown Hooks

| Piece | Where Configured | Role |
| --- | --- | --- |
| `STOPSIGNAL SIGTERM` | Dockerfile | Selects signal sent when Docker stops the container |
| `--stop-timeout 15` | `docker run` | Container stop grace timeout configured at creation |
| `docker stop -t 15` | Docker CLI | Timeout for a specific stop invocation |
| `stop_signal: SIGTERM` | Compose service | Selects stop signal |
| `stop_grace_period: 15s` | Compose service | Wait time before forced termination |
| `Runtime.addShutdownHook` | Java application | Closes server, drains work, runs cleanup |
| Framework shutdown hook | Spring Boot/Netty/Jetty/... | Built-in lifecycle hooks requiring config and timing measurement |

In this lab, the hook waits up to **8 seconds** for workers, while Docker waits **15 seconds**, leaving buffer for JVM hook startup, log flushing, and exit. This is not a universal SLA: real requests can exceed 8 seconds, and hanging external dependencies require bounded timeouts.

## 9. Lab: Stopping Java While Requests Are In Flight

### 9.1. Observe a Normal Stop

With `java-lab-service` running:

```bash
docker stop -t 15 java-lab-service
docker logs --tail 50 java-lab-service
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  java-lab-service
```

Logs typically show:

```text
shutdown requested: stop accepting
shutdown hook complete
```

Timing and exit codes vary by platform, JVM, and signal; **never judge graceful shutdown solely from exit code `0` or `143`**. Cross-check hook logs, stop duration, in-flight requests, `docker inspect`, and application state.

Start the existing container again for the next test:

```bash
docker start java-lab-service
curl --max-time 5 http://127.0.0.1:18088/health
```

`docker start` reuses the existing container without rebuilding the image or rereading Dockerfile edits. To apply a new image or config, recreate the container or use Compose `up`.

### 9.2. Send a `/slow` Request and Stop Cleanly

Open **two terminals**.

Terminal A (sends a ~4-second request):

```bash
curl --max-time 10 -v http://127.0.0.1:18088/slow
```

While the request is in flight, in Terminal B:

```bash
docker stop -t 15 java-lab-service
docker logs --tail 50 java-lab-service
```

If `curl` connected and the worker picked up the request **before `SIGTERM`**, the hook waits for the worker (up to 8 seconds here), giving the client a chance to receive `slow-work-complete`. If you stop too early before the server accepts the connection or the host stalls, the connection can fail; note this timing race rather than treating it as an absolute guarantee.

**Check question:** Why does `docker kill --signal=SIGKILL` differ from `docker stop`? Because `SIGKILL` prevents the JVM from running shutdown hooks or flushing state gracefully.

### 9.3. Verify Exit Code and Cause

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  java-lab-service
docker logs java-lab-service
```

`137` typically denotes `SIGKILL`, either from an OOM kill **or** a forced stop. `143` typically relates to `SIGTERM` in many Java/Linux setups without proving hooks finished everything. Judge graceful shutdown by **request completion, logs, transaction state, deadlines, and Docker/kernel events**.

## 10. Docker Compose for Java Services

Create `compose.yaml` in the **same lab directory as `Dockerfile`**:

```yaml
services:
  java-api:
    build: .
    image: java-lab-service:1
    ports:
      - "127.0.0.1:18089:8080"
    environment:
      APP_PORT: "8080"
    mem_limit: 512m
    cpus: 1.0
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: unless-stopped
```

**Note:** This Compose service binds host port `18089`, distinct from `18088` used in `docker run`, avoiding collisions if both run. `mem_limit: 512m` sets the hard memory limit per Compose/Engine support; `cpus` caps CPU; `stop_grace_period` sets the graceful stop window before forced kill.

Run:

```bash
docker compose -p java-lab-compose config
docker compose -p java-lab-compose up -d --build
docker compose -p java-lab-compose ps
curl --max-time 5 http://127.0.0.1:18089/health

docker compose -p java-lab-compose stop
docker compose -p java-lab-compose logs --tail 30 java-api

# After stop, start the existing container again.
docker compose -p java-lab-compose start

# When finished, tear down only this project.
docker compose -p java-lab-compose down
```

**Distinguish commands:** `stop` halts running containers and `start` resumes them; `down` removes Compose-managed containers and networks while preserving named volumes by default; `up` recreates containers and applies updated configurations when needed.

### 10.1. Hardening Options Worth Considering

For Java services that do not write to the root filesystem, evaluate extra hardening **after testing libraries and runtime behavior**:

```yaml
services:
  java-api:
    image: java-lab-service:1
    read_only: true
    tmpfs:
      - /tmp:size=64m
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
```

This is a **discussion snippet**, not a drop-in replacement for the lab file since it omits `build`/`ports`/`stop_grace_period`. `read_only: true` blocks rootfs writes; `/tmp` tmpfs serves apps needing temporary files. Tmpfs uses kernel memory and can interact with swap; never store large heap dumps or persistent uploads there.

`pids_limit` caps processes/threads via the pids controller—size it for your thread pools and JVM native threads. Setting it too low prevents Java from spawning threads at startup.

### 10.2. Healthchecks Require an Executable Present in the Final Image

Never copy blindly:

```dockerfile
# WRONG if the final image does not include curl.
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health || exit 1
```

Many runtime images lack `curl`, `wget`, or even a shell. Use an **in-app health subcommand**, a small tested probe binary, or an intentionally included tool in the final image. Healthchecks should be lightweight, bounded by timeouts, leak no secrets to stdout/stderr, and measure true readiness/liveness.

Compose `depends_on: condition: service_healthy` works only when the dependency defines a working healthcheck, and does not replace Java client reconnects if the dependency fails **after** startup.

## 11. Packaging Spring Boot / Maven and Gradle in Real Projects

The demo uses `javac` and `jar` directly because it has zero third-party dependencies. Real Spring Boot or Java backends normally run Maven or Gradle in a **builder stage**, produce a tested executable JAR, and copy only the artifact to the runtime stage.

### 11.1. Multi-Stage Maven Pattern with Explicit Artifact Name

Suppose the project includes Maven Wrapper `mvnw`, `.mvn/`, `pom.xml`, `src/`, and actually builds **`target/app.jar`** (e.g., configured via `finalName`/plugin):

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw

# BuildKit cache for Maven artifacts; never copy cache into runtime.
RUN --mount=type=cache,target=/root/.m2 \
    ./mvnw -B -DskipTests dependency:go-offline

COPY src/ src/
RUN --mount=type=cache,target=/root/.m2 \
    ./mvnw -B package

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080/tcp
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=65.0", "-jar", "/app/app.jar"]
```

**Mandatory precondition:** Your build plugin must actually emit `target/app.jar`; that **is not the default filename** for every Maven project. Avoid uncontrolled wildcards like `target/*.jar` if `original-*.jar` or multiple artifacts exist. Non-Spring-Boot JARs may also need different launch commands and classpaths.

Production pipelines should not skip tests: `./mvnw package` above **omits `-DskipTests`**; if tests run in a separate stage, record explicit test gates. Reproducible dependency resolution requires Maven Wrapper, dependency locking/versioning, repository policies, and governed artifact caches.

### 11.2. Gradle: Same Principles

With Gradle Wrapper, build in the JDK stage:

```bash
./gradlew --no-daemon clean test bootJar
```

Then copy **the exact JAR generated by `bootJar`** to the final image. Verify the filename and Gradle toolchain compatibility with Java 21. Never copy `.gradle`, `build/classes`, source, or caches into runtime if only the executable JAR is needed.

### 11.3. Layered JARs and `jlink`

**Layered Spring Boot JARs** separate dependencies from application classes to improve Docker build caching; use the matching `layertools` support for your Spring Boot version. **`jlink`** builds smaller custom Java runtimes from selected modules, requiring thorough testing of reflection, service loaders, crypto, charsets, JDBC/native modules, and end-to-end flows.

Never shrink an image by stripping modules or CA certificates before verifying functionality, TLS, and observability. The "smallest" image is not always the **easiest to operate or safest**.

## 12. Supply-Chain and Runtime Security

- **Trusted, patched base images:** control Java major/minor versions, distro (Jammy/Alpine), security patches, and multi-arch support; pin digests on release and bump regularly.
- **No root at runtime:** `USER 10001:10001`. If the app needs privileged ports, host files, or host permissions, fix the architecture rather than adding `--privileged`.
- **No secrets in images:** never `COPY .env`, service-account keys, or repo tokens into source/image layers. Enable BuildKit secret/SSH mounts strictly on trusted build steps.
- **Separate build and run:** compilers, wrappers, test tools, and Maven/Gradle caches belong in the builder, not runtime.
- **Filesystem permissions:** keep JARs and configs read-only, carving out explicit writable paths if needed. Test `read_only` + `tmpfs` thoroughly.
- **TLS and CAs:** the Java truststore can differ from the OS CA store; integrate corporate CAs cleanly instead of pointing `-Djavax.net.ssl.trustStore` to missing files or disabling verification.
- **Scanning and SBOMs:** scan OS/JRE/library CVEs, track licenses, provenance, and dependency graphs. Never call an image "safe" merely from its tag or absence of a JDK.
- **Networking:** publish only required ports; use Docker networks and service DNS between services alongside app-layer auth/TLS.
- **Health and readiness:** evaluate healthchecks conditionally; `EXPOSE` adds no probe, and restart policies do not auto-restart `unhealthy` containers.
- **Logs and data:** write logs to stdout/stderr, persist data in volumes, and enforce retention. Heap dumps and JFR files can contain sensitive data.

## 13. Common Failures and Fixes

| Symptom | Likely Cause | Inspection / Fix |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Compiled with newer Java than runtime | Check `java -version`, build target/release, align runtime |
| `no main manifest attribute` | JAR lacks `Main-Class` | Inspect build plugin/artifact; produce proper executable JAR |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing dependencies or classpath | Inspect fat/layered JAR and Maven/Gradle packaging |
| `exec: java: not found` | Final image lacks Java or has wrong `PATH` | Verify runtime base image and `ENTRYPOINT` |
| JVM OOMs even with `-Xmx` below container limit | Native/threads/direct buffers/Metaspace + heap exceed cgroup | Inspect `memory.current`/`events`, native allocations, thread counts |
| Exit code `137` | Kernel OOM kill or another `SIGKILL` | Check `.State.OOMKilled`, kernel/cgroup logs, stop events |
| `OutOfMemoryError: Java heap space` | Undersized heap or memory leak | Collect heap/GC metrics, profile, size for load |
| Java hangs ~10–15s then gets killed | `SIGTERM` never reached Java, hook hung, or grace too short | Check PID 1, exec form, logs, `stop_grace_period` |
| `/slow` request cut off | Arrived after stop, grace too short, or worker did not drain | Fix graceful server drain timeout and client retries |
| Container running, host port unreachable | Missing `-p`, bound wrong interface, or firewall | Check `docker port`, app logs, `0.0.0.0` bind |
| `permission denied` writing files | Non-root `USER` or read-only rootfs | Add writable path/volume with proper ownership; avoid root |
| HTTPS/SSL handshake failure | CA/truststore, SNI, TLS version, or proxy issue | Inspect truststore and TLS chain; never disable verify |
| Final image missing native library | Builder vs. runtime distro/arch mismatch or JNI deps | Compare glibc/musl and platform/ABI; build for target arch |
| No heap dump after OOM kill | Kernel `SIGKILL` prevents JVM dump generation | Monitor continuous metrics and configure dump volume/path |
| `docker exec ... jcmd` missing | Slim JRE lacks JDK debug tools | Use approved debug tooling; avoid shipping JDK everywhere |
| Slow builds redownloading Maven/Gradle | Cache invalidation or missing BuildKit cache | Use multi-stage builds, layered deps, and cache mounts |
| Compose `restart` ignores new JVM flags | `restart` does not recreate container config | Run `docker compose up -d` after reviewing changes |
| Healthcheck always `unhealthy` | Probe uses `curl` missing from runtime image | Verify probe executable and permissions in final image |

### 13.1. Layered Troubleshooting Flowchart

```mermaid
flowchart TD
    A["Java service failing in container"] --> B{"Is container running?"}
    B -->|"No"| C["Inspect exit code / OOMKilled,<br/>docker logs, JVM startup errors"]
    B -->|"Yes"| D{"Do HTTP/health respond?"}
    D -->|"No"| E["PID 1, port, bind interface,<br/>Docker network, logs"]
    D -->|"Yes"| F{"Are RAM/latency/GC stable?"}
    F -->|"No"| G["Heap + native + cgroup metrics,<br/>GC logs, thread counts"]
    F -->|"Yes"| H{"Does it stop gracefully?"}
    H -->|"No"| I["SIGTERM delivery, shutdown hook,<br/>grace period, in-flight requests"]
    H -->|"Yes"| J["Test deployment, scaling,<br/>security, backups"]
```

## 14. Pre-Production Checklist for Java Services

| Check | Minimum Criterion |
| --- | --- |
| JDK/JRE compatibility | Build and runtime match compatible Java major versions and bytecode targets |
| Final artifact | Tested JAR with all dependencies; exact artifact copied |
| Reproducibility | Base images and dependencies pinned/controlled with regular patch cadence |
| Non-root | Non-root runtime user with minimal file permissions |
| Signal delivery | Verified Java PID 1 or signal-forwarding init delivers `SIGTERM` |
| Graceful shutdown | Tested stopping under active requests/jobs; sufficient drain timeout and rollback |
| Memory budget | Hard container limit, heap target, native headroom, and OOM signals measured |
| CPU | `--cpus`/Compose CPU matched to JVM pool/GC/thread ergonomics |
| Observability | stdout/stderr logs, health metrics, GC/memory/latency, restart tracking |
| Security | TLS/CAs, zero image secrets, CVE/SBOM scans, least privilege |
| Filesystem | Read-only config, `/tmp`, dump/upload/log storage policies |
| Ports/network | Right bind interface, accurate `EXPOSE`, controlled port publishing |
| Compose | Explicit project name, `stop_grace_period`, resource limits, restart policy verified |
| CI/CD | Build/test, scan, sign/publish artifact, staged/canary deploy, rollback |

## 15. Hands-On Exercises and Self-Check Questions

### 15.1. Step-by-Step Exercises

1. Create `GracefulServer.java`, `Dockerfile`, and `.dockerignore` per Sections 3–4; build `java-lab-service:1`.
2. Run with `--memory=512m --cpus=1 --stop-timeout=15` and verify `curl /health` from host.
3. Check the Java version in the final image, UID/GID, `/proc/1/comm`, Docker `ENTRYPOINT`, and hard memory limit.
4. Inspect `-XshowSettings:vm` and `-XX:+PrintFlagsFinal` under `--memory=512m`; compare heap sizing against the preliminary 65% calculation.
5. Use `docker stats` and cgroup `memory.current`/`events` (if v2) to distinguish container memory from Java heap.
6. Run `docker stop -t 15`, confirm the shutdown hook logs and the container stops; start the same container again.
7. In two terminals, send `/slow` and stop mid-request. Record request outcome, logs, and stop duration.
8. Temporarily test a shell-form `ENTRYPOINT` **in a local test copy only** and analyze how signal forwarding changes. Never ship to production.
9. Add Compose `stop_grace_period: 15s` and `mem_limit: 512m`, exercising `config`/`up`/`stop`/`start`/`down` on the lab project.
10. Suppose an app needs 1 GiB heap and many native threads: draft a container memory budget reserving native, GC, and system headroom—without running OOM stress tests on shared hosts.
11. Design a Maven/Gradle Dockerfile for a Spring Boot project with tests and an executable JAR; explain why explicit artifact names matter.
12. Draft a rollout checklist covering Java patch updates, base digests, CVE scans, non-root runtime, and rollback.

### 15.2. Conceptual Questions

1. Why does the Java build stage use a JDK while runtime can use a JRE?
2. If built on Java 21 and run on Java 17, what error occurs and why?
3. How does `COPY --from=build` improve supply-chain security?
4. Does `EXPOSE 8080` make Java bind a port or publish a host port?
5. Why doesn't `-XX:MaxRAMPercentage=65` cap **total** container memory at 65%?
6. Which distinct resource boundaries do `-Xmx` and `--memory` enforce?
7. Can Metaspace, thread stacks, direct buffers, and JNI OOM a container before the heap fills?
8. Does Java 21 detect cgroup memory/CPU automatically, and how do you verify on the live runtime?
9. Why can `ENTRYPOINT java -jar app.jar` break `SIGTERM` handling on `docker stop`?
10. When does `Runtime.addShutdownHook` execute, and why does `SIGKILL` bypass it?
11. Why did the lab hook wait 8 seconds while Docker waited 15 seconds, rather than setting both to 8 seconds?
12. When `/slow` breaks mid-stop, how do you distinguish unaccepted requests, worker drain timeout, and kernel kills?
13. Does exit code `137` prove a Java OOME? Does exit code `143` prove graceful shutdown?
14. Why doesn't `docker compose restart` pick up updated `mem_limit` or `stop_grace_period` values?
15. Why might a non-root Java app still need a writable `/tmp` or volume even when the JAR is read-only?
16. Why can't a Spring Boot JAR with dependencies be packaged with the lab's class-only `jar` command?

## 16. Scoped Lab Cleanup

Once testing is complete and logs/containers are no longer needed:

```bash
# If the docker run container still exists.
docker rm -f java-lab-service

# If you ran the Compose stack in Section 10, target that project name.
docker compose -p java-lab-compose down

# Remove this image only after confirming no other container uses it.
docker image rm java-lab-service:1
```

Commands may print `No such container` or report an image in use if already removed or referenced. Never run `docker system prune` or `docker image prune -a` on shared hosts to clean up a lab.

You may keep the lab source directory for review; `docker compose down` does not delete host directories. If you added heap dumps, JFR files, or volumes in lab variants, clean up only inventoried artifacts you no longer need.

## 17. Summary of Technical Decisions

| Decision | Preferred Choice in Lesson | What to Verify |
| --- | --- | --- |
| Java build | Temurin 21 JDK | Compiler, build tool, JAR target |
| Java runtime | Temurin 21 JRE | Modules, CAs, native libs, architecture |
| Image layout | Multi-stage, copy JAR only | Artifact, digest, scans, layer cache |
| User | UID/GID 10001 | Filesystem ownership, temp writes |
| Heap | `MaxRAMPercentage` 65% **example** | Cgroup limit, native headroom, real load |
| Container memory | `--memory=512m` **example** | Peak working set, OOM/GC/latency |
| Java process | Exec-form `ENTRYPOINT` | PID 1 or signal-forwarding init |
| Graceful stop | `SIGTERM` + shutdown hook | Stop accepting, worker drain, timeouts |
| Docker stop | 15s **example** | Actual job/transaction durations |
| Connectivity | Bind `0.0.0.0:8080`, host loopback in lab | Firewalls, TLS, service network |
| Compose | `mem_limit` + `stop_grace_period` | Recreation policy, runtime support |

**Conclusion:** Packaging Java services well requires the right **runtime**, a **memory budget covering both JVM heap and native regions**, and a testable **`SIGTERM` → graceful shutdown → process exit** path. When those three layers align with your Dockerfile, resource limits, and Compose config, your image becomes a predictable, operable deployment unit.

## References

- [Docker Docs — Java language-specific guide](https://docs.docker.com/guides/java/): multi-stage Java builds, Maven/Spring Boot, runtime images.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating builder/runtime and `COPY --from`.
- [Eclipse Temurin official Docker image](https://hub.docker.com/_/eclipse-temurin): JDK/JRE tags, image layout, custom runtimes/`jlink`.
- [Oracle JDK 21 — The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `UseContainerSupport`, `MaxRAMPercentage`, `Xmx`, `XshowSettings`, `NativeMemoryTracking`, JVM flags.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): hard memory limits, CPU constraints, OOM behavior.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): exec/shell `ENTRYPOINT`, `USER`, `EXPOSE`, `STOPSIGNAL`.
- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals, grace timeouts, `SIGKILL`.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--memory`, `--cpus`, `--stop-timeout`, port publishing.
- [Docker Compose Specification — Container](https://docs.docker.com/reference/compose-file/container-spec/): `stop_grace_period`, `stop_signal`, `read_only`, resource limits.
- [Docker Docs — Compose FAQ](https://docs.docker.com/compose/support-and-feedback/faq/): exec-form PID 1 and signal forwarding.
- [Linux kernel documentation — cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): `memory.max`, `memory.current`, `memory.events`.
