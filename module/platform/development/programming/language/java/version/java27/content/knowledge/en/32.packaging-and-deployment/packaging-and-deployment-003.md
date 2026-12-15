# Building Container Images with Appropriate Runtime and Permissions

Packaging a Java 27 program into a container is not simply `COPY app.jar` followed by `java -jar`. A production-ready image requires the **right runtime version**, **matching dependencies and native libraries**, **least-privilege execution**, **resource limits**, and a **clear process lifecycle**. If you only verify that “the container starts”, the service can still fail on `SIGTERM`, when starting with a non-root UID, accessing TLS, writing temporary files, or running under constrained RAM.

Within the **Packaging and Deployment** chapter, this lesson uses current **Java 27** APIs and tools: `javac`, `jdeps`, `jlink`, `java`, Docker multi-stage builds, and Linux container security configurations. It avoids outdated workarounds relying on unsupported JVM flags, and does not assume the smallest image is automatically the best image.

After this lesson, you will be able to:

- Distinguish between a JAR, JDK, JRE, `jlink` runtime, and container image.
- Create a two-stage Dockerfile: a JDK 27 builder stage and a runtime stage containing only the Java runtime and application.
- Run the Java process as a non-root UID/GID, with a read-only filesystem and controlled temporary storage.
- Distinguish `EXPOSE` from port publishing, exec-form `ENTRYPOINT` from shell form, and liveness from readiness.
- Budget RAM and CPU without confusing the `-Xmx` heap limit with total process memory.
- Verify compatibility for native libraries, CAs, JNI, multi-architecture builds, image digests, and deployment workflows.

> Examples target **Linux containers**. Windows containers use different runtimes, accounts, and permission models. The commands in this lesson are practice templates, not outputs observed on your infrastructure.

## 1. Components of a Java Container

```mermaid
flowchart TD
    A["Java 27 source code"] --> B["javac / Gradle / Maven"]
    B --> C[".class / JAR"]
    D["JDK 27 and jlink"] --> E["Java runtime"]
    C --> F["Container image"]
    E --> F
    G["OS libraries / CA / timezone"] --> F
    H["USER / ENTRYPOINT / ENV / EXPOSE"] --> F
    F --> I["Container runtime"]
    J["CPU, RAM, filesystem, network, secrets"] --> I
    I --> K["Running Java process"]
```

A **JAR** stores application bytecode and resources, and does not necessarily contain a JVM. A **Java runtime** contains the `java` binary along with required modules and libraries. A **container image** comprises filesystem layers and metadata. A **container** is a running instance with processes, namespaces, cgroups, networking, and mounts configured by the runtime.

Linux containers **share the host kernel** and do not carry their own kernel. Therefore, while Java bytecode is generally portable, `libjvm.so`, JNI libraries, and `jlink`-generated runtimes remain bound to OS, libc, and CPU architecture.

| Component | Role | What to Pin / Verify |
|---|---|---|
| Source and application | Logic and bytecode | Commit, dependencies, Java target |
| Builder JDK | Compilation and packaging | JDK 27 vendor/patch, Gradle/Maven version |
| Java runtime | Executes the program | Modules, native libs, certificate store |
| OS base | Linux userland | Distro, libc, patches, architecture |
| Image | Deployment artifact | Tag, image digest, SBOM |
| Security context | Process privileges | UID/GID, capabilities, seccomp |
| Runtime limits | System resources | Heap + native memory, CPU, PIDs, volumes |
| Orchestrator | Deployment/monitoring | Health probes, graceful shutdown, networking |

## 2. Choosing a JDK Image, JRE Image, or Custom Runtime

A Java 27 application is commonly deployed in one of three ways:

| Option | Pros | Trade-offs |
|---|---|---|
| Full JDK 27 | Easy access to tools like `jcmd`, `jfr`, debugging | Many unnecessary tools in production images |
| Vendor JRE 27 | Easy to use, includes many modules, less configuration effort | May include modules the app does not use |
| `jlink`-built runtime | Bundles only selected modules; controlled footprint | Must test dynamically loaded modules, service providers, CAs, and native deps |

**Workflow recommendation:** use **JDK 27 in the builder stage**, then choose a **JRE 27 or `jlink` runtime in the final stage**. Do not carry source code, test reports, compilers, Gradle/Maven caches, or credentials from the builder into the runtime image.

For dependency-heavy frameworks like Spring Boot, a **vendor JRE** is often an easier-to-maintain starting point; a custom `jlink` runtime fits better once the module graph is controlled and backed by thorough integration tests. Do not optimize an image by removing random modules just to hit a smaller MB number.

## 3. Docker Multi-Stage Builds and Trust Boundaries

A Dockerfile can contain multiple `FROM` statements. Each stage has its own filesystem. The final stage receives only files explicitly copied via `COPY --from=...` alongside the contents of its runtime base image.

```text
STAGE build:
  JDK 27 + source + javac/jlink + build caches
                   |
                   | COPY required outputs only
                   v
STAGE runtime:
  OS base + custom Java runtime + compiled classes
  USER non-root + ENTRYPOINT Java
```

Benefits:

1. Excludes build tools and source code from the final layer.
2. Separates the privileged/resource-heavy build layer from the runtime layer.
3. Makes it easy to inspect exactly which files exist in the final image.
4. Supports build cache optimization without embedding caches inside the runtime image.

**Multi-stage builds do not automatically grant least privilege.** If the final stage still runs as `USER root`, copies files containing secrets, or pulls an unverified mutable base image, the pipeline falls short.

## 4. Sample Java 27 App with a /live Endpoint

To keep the example self-contained, we create a small HTTP server using the JDK's **`jdk.httpserver` module**, requiring no external dependencies. The server listens on `0.0.0.0:8080` and returns `alive` for `GET /live`.

Project structure:

```text
container-demo/
├── Dockerfile
├── .dockerignore
└── src/
    └── demo/
        └── App.java
```

Contents of `src/demo/App.java`:

```java
package demo;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public final class App {

    private App() {}

    private static void handleHealth(HttpExchange exchange)
            throws IOException {
        try (exchange) {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            byte[] body = "alive\n".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8"
            );
            exchange.sendResponseHeaders(200, body.length);

            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
            System.getenv().getOrDefault("PORT", "8080")
        );
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid PORT");
        }

        var server = HttpServer.create(
            new InetSocketAddress("0.0.0.0", port), 0
        );
        server.createContext("/live", App::handleHealth);

        var executor = Executors.newVirtualThreadPerTaskExecutor();
        server.setExecutor(executor);

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            System.out.println("Shutdown signal received");
            server.stop(2);
            executor.close();
        }, "shutdown"));

        server.start();
        System.out.println("HTTP server listening on port " + port);
    }
}
```

In Java SE 27, `HttpExchange` implements `AutoCloseable`, so `try (exchange)` closes request/response resources cleanly. The `jdk.httpserver` module is an official JDK API; `com.sun.net.httpserver` is **not** an internal API requiring `--add-exports`.

This program is suitable only for learning packaging and lifecycle concepts. A production HTTP server needs TLS termination, authentication, routing, rate limiting, metrics, timeouts, and error handling. `server.stop(2)` stops accepting new requests and gives active exchanges time to finish; for handlers performing I/O that could hang, you need deadline-bounded shutdown, cancellation, and an explicit draining policy.

## 5. Complete Dockerfile: jlink Runtime + Non-Root

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: Java 27 compilation tools.
FROM eclipse-temurin:27-jdk-resolute AS build

WORKDIR /src
COPY src/demo/App.java ./src/demo/App.java

RUN set -eu; \
    mkdir -p /out/classes; \
    javac --release 27 \
      --add-modules jdk.httpserver \
      -d /out/classes /src/src/demo/App.java; \
    jlink \
      --add-modules jdk.httpserver \
      --no-header-files \
      --no-man-pages \
      --compress=zip-6 \
      --output /out/java

# Stage 2: Linux userland ABI-compatible with builder.
FROM ubuntu:26.04 AS runtime

ENV JAVA_HOME=/opt/java
ENV HOME=/tmp
ENV PORT=8080

WORKDIR /opt/app

COPY --from=build /out/java /opt/java
COPY --from=build /out/classes /opt/app/classes

USER 10001:10001

EXPOSE 8080
STOPSIGNAL SIGTERM
ENTRYPOINT ["/opt/java/bin/java", "-XX:MaxRAMPercentage=60.0", \
            "-cp", "/opt/app/classes", "demo.App"]
```

Key choices:

- `eclipse-temurin:27-jdk-resolute`: builder containing JDK 27 on Ubuntu Resolute. This tag is for **demonstration**; in releases, pin a verified digest after vetting.
- `javac --release 27`: compiles source targeting Java 27.
- `jlink --add-modules jdk.httpserver`: creates a custom runtime, pulling in required module dependencies (including `java.base`).
- `--compress=zip-6`: current `jlink` syntax in Java SE 27. The older numeric `--compress=2` is deprecated and should not be used in new examples.
- `ubuntu:26.04`: runtime OS from the same Ubuntu 26.04 family as the builder, reducing glibc incompatibility risk. Still verify native libraries and target architecture in practice.
- `USER 10001:10001`: runs Java with a non-root numeric UID/GID without requiring a user entry in `/etc/passwd`. Apps needing a username-based home directory lookup must be checked separately.
- Exec-form `ENTRYPOINT`: runs the JVM directly as the main process instead of wrapping it under `/bin/sh -c`.
- `EXPOSE 8080`: documents the port only; does not publish it to the host.
- `-XX:MaxRAMPercentage=60.0`: illustrates a heap ratio limit, **not** a total memory cap or universal formula for every workload.

**Note:** For real releases, both the **builder base** and **runtime base** need verified digests. The tags above may receive updates over time. This example also omits enterprise TLS/CA setup, JNI providers, SBOMs, and full observability.

## 6. Using a Vendor JRE Instead of jlink

If the project already produces a tested executable JAR, manually linking a runtime may not be necessary:

```dockerfile
# Template when app.jar is built in a format supported by java -jar.
FROM eclipse-temurin:27-jre-resolute

WORKDIR /opt/app
COPY app.jar /opt/app/app.jar

USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
```

This template **only works when** `app.jar` defines a proper `Main-Class`/entry point and bundles or references its application dependencies. A regular library JAR does not automatically become executable; a JAR missing dependencies will throw `ClassNotFoundException`.

When packaging with Maven or Gradle, pin plugin versions, lock the dependency graph, verify the classpath, exclude test-only files, and use tested artifacts. For framework executable JARs with custom layouts, follow the framework's recommended launch method.

## 7. Dockerignore and Build Context Safety

Use `.dockerignore` to prevent sending unnecessary files and sensitive data to the builder:

```dockerignore
.git
.gradle
build
target
.idea
.vscode
*.log
*.pem
*.key
*.p12
.env
.env.*
**/node_modules
**/.DS_Store
```

Adjust patterns to fit your project. The example above would not fit if a public-source `.p12` were required at build time (which would need a secure provisioning design), or if a different workflow intentionally copied artifacts out of `build/`.

`.gitignore` **does not replace** `.dockerignore`. Avoid `COPY . .` before auditing the build context; the best practice is to copy only needed files into each stage. Never bake private keys, passwords, tokens, `.env` files, or `.git` into a production image.

## 8. Building, Running, and Inspecting the Sample Image

These commands target Docker CLI on a Unix-like shell, assuming the project already contains the files above:

```shell
docker build -t java27-health:dev .

# Inspect Java in the final runtime without needing a shell installed.
docker run --rm --entrypoint /opt/java/bin/java \
  java27-health:dev -version

docker run --rm --entrypoint /opt/java/bin/java \
  java27-health:dev --list-modules

# Run with restricted permissions.
docker run --rm --name java27-health \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --memory=512m --cpus=1 \
  -p 127.0.0.1:8080:8080 \
  java27-health:dev
```

In another terminal:

```shell
curl --fail --show-error http://127.0.0.1:8080/live
```

Expected output:

```text
alive
```

`curl` runs **on the host**; the minimal image does not need `curl`. On Windows PowerShell, use an appropriate HTTP client and adapt shell line continuations.

| Flag / Setting | Meaning |
|---|---|
| `--read-only` | Container root filesystem is read-only |
| `--tmpfs /tmp:...` | Allows temporary writes only in a size-capped RAM mount |
| `--cap-drop=ALL` | Drops unnecessary Linux capabilities |
| `no-new-privileges=true` | Prevents privilege escalation via corresponding OS mechanisms |
| `--memory=512m` | Container RAM limit |
| `--cpus=1` | CPU quota limit |
| `-p 127.0.0.1:8080:8080` | Publishes the service only on host loopback |
| `--rm` | Removes the container after exit |

To inspect UID metadata:

```shell
docker image inspect java27-health:dev \
  --format '{{.Config.User}}'
```

Expected output is `10001:10001`. However, the runtime can override the user via `docker run --user` or Kubernetes `securityContext`, so verify on the deployed instance when needed.

**Do not use `--privileged` as a testing pattern.** Broad privileges can mask permission failures that production needs to catch early.

## 9. Execution Permissions: Non-Root, File Ownership, and Ports

Running `USER root` inside a container is not equivalent to host root in all configurations, yet it expands the process's privileges inside the container and can widen blast radius when mounting host resources or if runtime vulnerabilities exist.

Recommendations:

- Run with a **fixed non-zero UID/GID**.
- Keep code, class files, and the Java runtime **read-only** to the app user.
- Grant write access only to one or a few necessary directories; prefer bounded mounts or tmpfs.
- Never use `chmod -R 777 /`, never make all of `/opt/java` writable, and do not use `sudo` at runtime.
- Use an unprivileged port such as `8080` inside the container, then map `80`/`443` via networking infrastructure.

Permission layout example:

```text
/opt/java/         root-owned, executable/readable
/opt/app/classes/  root-owned, readable
/tmp/              writable, ephemeral, size-limited
/data/             created only when business logic actually requires it
/run/secrets/      read-only, separate permission policy
```

Non-root **does not require every file to be owned by the app user**. If only read/execute access is needed, root-owned files with appropriate permissions help prevent a compromised process from modifying its own binaries.

**Ports:** `EXPOSE 8080` is image metadata; it does not open a host port. The app must bind `0.0.0.0` or the appropriate container network interface, and the runtime must publish the port via `-p`/Service. If Java binds only `127.0.0.1` **inside the container**, a host-published port typically will not be reachable as expected.

## 10. Read-Only Filesystem and Temporary Storage

`--read-only` is an effective hardening layer: it prevents the process from modifying the container's root filesystem. That does not mean the container has zero writable paths: volumes, bind mounts, tmpfs, or orchestrator-provisioned mounts remain writable.

A Java application may need space to:

- Create temp files under `java.io.tmpdir` (usually `/tmp`).
- Extract native/JNI libraries or stage uploads.
- Store bounded caches and regenerable temporary data.
- Write business state managed separately.

Classify **data types**:

| Data | Suitable Storage |
|---|---|
| Disposable temp files | `/tmp` on a size-limited tmpfs |
| Application logs | stdout/stderr or a managed log sink |
| Secrets | Secret store or dedicated read-only mount |
| Persistent business data | Database/object storage/volume with backup contracts |
| Read-only configuration | Platform Config/Secret mount |
| Regenerable cache | Cache service/volume or bounded tmpfs |

Example:

```shell
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  java27-health:dev
```

If you set `noexec` on `/tmp`, libraries that extract native binaries into the temp directory may fail to execute. Do not widen permissions indiscriminately; identify exactly which library needs executable files and design a separate narrowly scoped mount if truly required.

**Never rely on the container's writable layer to persist data across restarts.** When a container is replaced or removed, anything stored only in that layer is lost.

## 11. Capabilities, seccomp, and No Privilege Escalation

A non-root user is foundational, not sufficient on its own. Linux containers offer additional OS-level privilege restrictions:

| Mechanism | Purpose | What to Check |
|---|---|---|
| `--cap-drop=ALL` | Drops unused Linux capabilities | Re-add only capabilities proven necessary |
| `no-new-privileges` | Blocks certain process privilege-escalation paths | Does not replace non-root or seccomp |
| seccomp | Filters system calls | Overly strict profiles can break JVM/JIT or thread creation |
| AppArmor/SELinux | Mandatory access control | Depends on host/runtime |
| Rootless Docker/user namespaces | Reduces daemon privilege or remaps users | Does not replace image `USER` |
| Network policy | Restricts connectivity paths | Requires supporting orchestration infrastructure |

Do not run:

```shell
docker run --privileged java27-health:dev
```

as a “quick fix” for permission errors. If the process cannot write to `/data`, check UID, owner/mode, and mounts; if it cannot bind port 80, use port 8080 and map externally; if TLS fails, inspect CAs rather than granting broader kernel privileges.

Enabling debug/trace modes or JVM diagnostic tools may require specific privileges or support packages; in production, use separately authorized debug environments rather than elevating all service containers.

## 12. PID 1, SIGTERM, and Graceful Shutdown

The container runtime sends signals to request process termination. Docker defaults to `SIGTERM` first, followed by `SIGKILL` after a timeout. Orchestrators like Kubernetes also enforce a termination grace period.

Compare:

```dockerfile
# Recommended: Java runs directly as the container's main process.
ENTRYPOINT ["/opt/java/bin/java", "-cp", "/opt/app/classes", "demo.App"]

# Avoid unless justified: spawns a parent shell.
ENTRYPOINT java -cp /opt/app/classes demo.App
```

The shell form runs via `/bin/sh -c`, which can prevent signals from reaching Java as intended. If a shell script is genuinely needed to prepare environment variables before launch, end the script with `exec java ...` so the shell hands off PID 1 to the JVM.

Shutdown hook:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    // 1. Stop accepting new requests.
    // 2. Give in-flight tasks a chance to complete.
    // 3. Close DB/network/telemetry with timeouts.
    // 4. Exit.
}));
```

A service must set a deadline for draining. If a request hangs indefinitely, a shutdown hook waiting forever will force the container runtime to send `SIGKILL`. `SIGKILL` cannot be caught by the application, and shutdown hooks are not guaranteed to execute in all scenarios (such as forced kills or fatal crashes).

### Do Not Confuse Shutdown Flow with Exception Handling

`try-with-resources` closes resources within a single Java method; a shutdown hook manages the process-wide lifecycle. Both must work together when an application owns long-running servers, executors, JDBC pools, or native libraries.

The HTTP server example in Section 4 explicitly calls `server.stop(2)` and `executor.close()`, which suffices to illustrate the principle. For APIs executing long transactions, stop accepting requests, wait for active requests within a bound, cancel timed-out tasks, and verify idempotency before exiting.

## 13. Liveness, Readiness, and Startup Probes

Probes serve distinct purposes:

| Probe | Question | When Failing |
|---|---|---|
| **Startup** | Has the app finished initializing? | Delays liveness/readiness checks until startup succeeds |
| **Readiness** | Can this instance accept new requests? | Orchestrator stops routing new traffic to the instance |
| **Liveness** | Does the process need to be restarted? | Orchestrator may restart the container |

A liveness endpoint **should rarely depend on external databases or upstream HTTP services**, as transient downstream outages could trigger cascading restarts across all pods. Readiness may check essential serving dependencies, while still avoiding overly expensive probes.

Our sample only exposes `/live`. If real readiness is needed, implement `/ready` based on initialization state and serving capacity. Do not copy `/live` and claim business readiness is measured.

### Do Not Add curl to Minimal Images Just for HEALTHCHECK

A Dockerfile supports:

```dockerfile
# Syntax example only when the image ALREADY contains curl.
HEALTHCHECK --interval=30s --timeout=3s \
  CMD ["curl", "--fail", "http://127.0.0.1:8080/live"]
```

**Do not add this HEALTHCHECK snippet to the lesson's `jlink` Dockerfile**, because that image does not contain `curl`. Adding it would cause healthchecks to fail due to a missing binary, not because the Java server died.

In Kubernetes, HTTP probes are executed by kubelet and do not require `curl` inside the container. In standalone Docker, you can use a purposefully packaged binary probe or external monitoring.

`EXPOSE` is just metadata, and `HEALTHCHECK` is not an authentication mechanism. Do not expose admin/diagnostic endpoints to the Internet unnecessarily.

## 14. Java 27 cgroup Awareness: Heap Is Not Total RAM

HotSpot JVM on Linux detects container CPU and memory limits via `-XX:+UseContainerSupport`, enabled by default. Actual cgroups and runtime configuration determine the limits the JVM sees.

What must be distinguished:

```text
Container RAM limit
  ├── Java heap (-Xmx / MaxRAMPercentage)
  ├── Metaspace
  ├── Code cache / JIT
  ├── Platform thread stacks, carrier threads
  ├── Direct ByteBuffers and FFM native allocations
  ├── GC/JVM native metadata
  └── JNI/native library memory
```

`-Xmx` bounds only the **heap**. Setting `-Xmx512m` in a container limited to 512 MiB can still get the container OOM-killed even before the Java heap fills up, because total RAM includes many other regions.

In this lesson's Dockerfile:

```text
-XX:MaxRAMPercentage=60.0
```

is used as an example: the JVM sets max heap as a percentage of detected memory, provided other flags do not override it and ergonomics match. **Do not mechanically assume it will always equal exactly 307.2 MiB in a 512 MiB container**; observe actual sizing in practice.

Inspect how the JVM sees the container:

```shell
docker run --rm --memory=512m --cpus=1 \
  --entrypoint /opt/java/bin/java java27-health:dev \
  -XX:MaxRAMPercentage=60.0 -XshowSettings:system -version
```

You can also inspect `-XshowSettings:vm` and HotSpot container logging (`-Xlog:os+container=info` or trace level when diagnosing). Do not disable `UseContainerSupport` based on tuning advice written for legacy JDKs.

### GC and RAM in JDK 27

HotSpot JDK 27 uses **G1 by default** when included in the build (JEP 523). In small containers, still measure GC pauses, CPU, native memory, and live heap set; do not assume a different GC will solve every OOM. When testing ZGC or another collector, verify the runtime supports it and benchmark under representative load.

## 15. CPU Quotas, Thread Pools, and Virtual Threads

`--cpus=1` caps available CPU time; virtual threads do not turn one CPU into many CPUs. The JVM can use cgroup CPU quotas/cpusets when sizing GC workers and thread pools.

In environments needing manual tuning, HotSpot supports:

```text
-XX:ActiveProcessorCount=2
```

This flag overrides the processor count the JVM uses for certain heuristics. Do not apply it mechanically: setting it higher than the CPU quota can increase contention or throttling; setting it too low can hurt throughput.

For high-traffic services, alongside CPU quota, monitor:

- Active in-flight requests and admission limits.
- Database or downstream HTTP connection pools.
- Object allocation and GC rates.
- Blocking native calls and Java thread stacks.
- Executor configuration, virtual threads, and cancellation.

**Thread limits, downstream resource limits, and CPU limits are three separate problems.** They can coexist in the same system.

## 16. Determining Runtime Modules with jdeps and jlink

`jlink` assembles modules and their module dependencies into a minimal Java runtime. In the example, root module `jdk.httpserver` pulls in its required dependencies.

```shell
jlink \
  --add-modules jdk.httpserver \
  --no-header-files --no-man-pages \
  --compress=zip-6 \
  --output out/java
```

Verify the runtime:

```shell
out/java/bin/java -version
out/java/bin/java --list-modules
```

`jdeps` analyzes static bytecode dependencies. Example for a JAR with unpacked library JARs:

```shell
jdeps --multi-release 27 \
  --print-module-deps \
  --class-path 'lib/*' \
  app.jar
```

The output is a comma-separated module list usable as input to `jlink --add-modules`.

**Do not treat `jdeps` as a detector for all dynamic dependencies.** It does not necessarily see:

- `Class.forName` and reflection.
- `ServiceLoader` or runtime-selected providers.
- Dynamically loaded JDBC drivers or crypto providers.
- Frameworks with custom classloaders or nested fat JARs.
- Native libraries/JNI.
- Production-only code paths such as email, TLS, locales, and databases.

When service providers matter, inspect provider modules and consider `jlink --bind-services` if required by contract; re-evaluate runtime size and contents afterward. Module graph optimization requires integration tests against the **exact packaged runtime**, not static analysis alone.

### Java 27 jlink Syntax

Per Java 27 `jlink` documentation, use `--compress=zip-6` or the `zip-0` through `zip-9` range. Numeric values `0`, `1`, `2` are **deprecated** legacy syntax; do not put `--compress=2` into new build examples.

## 17. Classpath, Fat JARs, and Frameworks

For applications with multiple libraries, how you launch depends on the artifact:

| Artifact Type | Example Launch Command | Notes |
|---|---|---|
| Executable JAR with manifest and proper dependencies | `java -jar app.jar` | Not every JAR declares `Main-Class` |
| Classes + separate JARs | `java -cp "classes:lib/*" demo.App` | Classpath on Linux uses `:` |
| Named module | `java --module-path mlib -m demo.app/demo.Main` | Requires an accurate module graph |
| Framework executable JAR | Per the framework/plugin used | May use nested JARs or custom launchers |

Do not assume `java -jar app.jar` automatically loads sibling JARs next to it. If a dependency is absent from the manifest/classpath or unpackaged, the runtime may throw `ClassNotFoundException` or `NoClassDefFoundError`.

For Spring Boot and other frameworks, use artifacts generated by their official plugins, test with the chosen JRE/JDK, and consider layered JARs/CDS when backed by performance measurements. Never strip modules or native libraries solely to shrink the image.

## 18. OS/libc/JNI Compatibility and Multi-Architecture

Java bytecode is relatively portable, but the `java` launcher and JVM runtime produced by `jlink` contain **native binaries**. They must match:

- CPU: AMD64 differs from ARM64.
- OS/kernel: Linux is not Windows or macOS.
- libc/ABI: Ubuntu/Debian glibc is not compatible by default with Alpine musl.
- JNI/native dependencies: must include builds matching each library's target.
- CA/locale/timezone/font packages if actually used by the app.

Do not copy a `jlink` runtime built on Ubuntu AMD64 to Alpine ARM64 expecting `java` to run just because class files are Java. Choose a runtime base from the same ABI family, and build separately per architecture or use a verified cross-build toolchain.

Check OS/architecture:

```shell
docker image inspect java27-health:dev \
  --format '{{.Os}}/{{.Architecture}}'
```

For multi-arch images, verify binaries and native dependencies on **each platform**, not merely that the manifest lists multiple entries.

**Distroless** reduces surface area by omitting shells and package managers, yet makes debugging harder and requires carefully verifying glibc, certificates, UIDs, modules, and JNI. Never choose an image solely for having the smallest size.

## 19. Secrets, Runtime Config, and CA Certificates

A production image should be built from verified sources and inputs, without embedding passwords or deployment-specific tokens.

**Do not do this:**

```dockerfile
# Bad example: never embed secrets in image metadata or layers.
ENV DATABASE_PASSWORD=hardcoded-secret
ARG PRIVATE_TOKEN=secret-value
RUN echo "$PRIVATE_TOKEN" > /opt/app/token
```

Dockerfile `ARG` and `ENV` can appear in image history, metadata, or build provenance. Even if a file is deleted in a later layer, its bytes can persist in earlier layers. Never log secret values during builds.

### Build-Time Secrets

When accessing a private artifact repository/registry during build, use **BuildKit secret mounts** instead of passing tokens via `ARG`:

```dockerfile
# Template illustrating secret mounting only; real builds need valid commands.
RUN --mount=type=secret,id=repo_token \
    test -s /run/secrets/repo_token
```

Secret mounts are scoped to that command. However, a poorly written build script can still leak secrets to logs or output files; mounting alone cannot prevent every leak.

### Runtime Secrets

At runtime:

- Prefer a secret store or managed file mount with read permissions scoped to the app UID.
- Environment variables are convenient but may be exposed via inspect/diagnostic tools given sufficient privileges; follow organizational policy.
- Never pass passwords on the command line where process listings can expose them.
- Never copy `.env`, private keys, certificates with private keys, or tokens into the image.
- Decouple secret rotation from image builds whenever possible.

### CAs and Truststores

Java apps making HTTPS calls need an **appropriate truststore and security providers**. A `jlink` custom runtime includes Java security configuration for the selected modules, while internal certificate authorities or minimal base OS images may need extra setup.

Options include:

1. Provision CAs according to JDK vendor and base image policy.
2. Mount a managed truststore into the container read-only.
3. Configure HTTP/TLS clients to use the truststore per application policy.
4. Test real TLS handshakes against target endpoints in integration tests.

Never use `trust-all` or disable hostname verification just to make TLS “work”. Doing so removes core TLS authentication guarantees.

## 20. Digest Pinning, Immutable Images, and SBOMs

Docker tags such as:

```dockerfile
FROM eclipse-temurin:27-jdk-resolute
```

are **mutable labels** that can change over time as vendors release patches. To pin exact input images, use the image **digest**:

```dockerfile
# Structural example only: does not contain a real digest.
FROM eclipse-temurin:27-jdk-resolute@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

This value **cannot be run as-is**: replace the placeholder with a valid digest from a trusted registry verified per organization policy. Both the builder base and runtime base must be controlled.

| Reference Type | Guarantee |
|---|---|
| Tag like `:27-jre-resolute` | Readable, but may point to different bytes after vendor updates |
| Digest `@sha256:...` | References an exact immutable image content artifact |
| Verified signature/provenance | Proves identity and build process within a trust system |
| SBOM | Inventories components for vulnerability and license analysis |

Digest pinning **does not** automatically receive new patches. Establish a controlled update workflow:

1. Monitor security advisories and released JDK 27 versions.
2. Propose digest updates via pull requests.
3. Verify provenance/identity and scan results.
4. Rebuild, run functional and security tests.
5. Publish the new image and deploy by the new digest.
6. Retain the old digest for intentional rollback.

An **SBOM** (e.g., SPDX or CycloneDX) aids component inventory. It does not by itself prove an image is secure or unaltered. Combine SBOMs with checksums, signing, vulnerability management, and other release evidence.

## 21. Kubernetes: securityContext, Resources, and Probes

A Kubernetes Deployment can enforce runtime policies explicitly rather than relying solely on Dockerfile `USER` metadata. The example below assumes the image is published to a registry with a real digest.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java27-health
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java27-health
  template:
    metadata:
      labels:
        app: java27-health
    spec:
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: java27-health
          image: registry.example/java27-health@sha256:<VERIFIED_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          livenessProbe:
            httpGet:
              path: /live
              port: http
            initialDelaySeconds: 5
            periodSeconds: 15
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /live
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
          volumeMounts:
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
```

Notes:

- `runAsNonRoot`, `runAsUser`, and `runAsGroup` enforce application identity.
- `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, and `RuntimeDefault` restrict Linux process privileges.
- `readOnlyRootFilesystem` protects the root filesystem; `emptyDir` provides temp storage and counts toward memory limits.
- `requests` guides scheduling; `limits` enforces container resource ceilings.
- HTTP probes are executed by Kubernetes, **no `curl` needed inside the image**.
- `terminationGracePeriodSeconds` must match the app's shutdown and draining duration.

`registry.example` and the digest are placeholders. This YAML cannot be applied to a live cluster without substituting a valid image and pull permissions.

**Only because the sample app lacks separate readiness state**, the readiness probe in the example hits `/live`. For services depending on databases, caches, or migrations, add `/ready` reflecting ability to serve requests instead of treating liveness and readiness as identical.

### Mapping Ports via a Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: java27-health
spec:
  selector:
    app: java27-health
  ports:
    - port: 80
      targetPort: http
  type: ClusterIP
```

The Service forwards **cluster-internal** port 80 to port 8080 inside the Pod. The JVM never needs to bind port 80 or run as root. To expose traffic to the Internet, configure an appropriate Ingress/Gateway/LoadBalancer, TLS, authentication, and NetworkPolicy.

### Startup Probe

If an app takes 90 seconds to start, a liveness check starting after 5 seconds can cause a restart loop. Use `startupProbe` or tune startup thresholds after measuring real warm-up time. Do not increase timeouts indefinitely just to hide startup errors.

## 22. Multi-Platform Images and Native Architecture

Docker Buildx can build and publish multiple architectures:

```shell
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example/java27-health:1.0.0 \
  --push .
```

However, a multi-platform build **does not automatically cross-compile an arbitrary native Java runtime**. `jlink` runs on a JDK for one platform and emits a runtime containing native binaries for that platform. Builders must support target platforms via native nodes, proper emulation, or verified toolchains.

Inspect the manifest:

```shell
docker buildx imagetools inspect \
  registry.example/java27-health:1.0.0
```

After publishing, record digests and sign/verify artifacts per policy. For multi-arch images, distinguish the **OCI image index digest** from the **platform manifest digest**; signing and deployment tools must agree on which object is verified.

Never reuse `/opt/java` from an AMD64 build as an ARM64 runtime simply by changing `--platform`. Also verify JNI libraries, fonts/native dependencies, and CAs/locales per architecture.

## 23. Recommended CI/CD Workflow

A trustworthy pipeline must verify **both artifact contents and runtime execution policies**:

```mermaid
flowchart TD
    A["Checkout source at fixed commit/tag"] --> B["Pinned JDK 27 + Gradle/Maven Wrapper"]
    B --> C["Dependency verification and build/test"]
    C --> D["Multi-stage Docker build from verified base digests"]
    D --> E["Smoke test: non-root, readonly, limits, /live"]
    E --> F["Verify graceful shutdown and logs"]
    F --> G["Vulnerability scan + SBOM"]
    G --> H["Sign/attest image, record digest"]
    H --> I["Publish to trusted registry"]
    I --> J["Deploy by digest, monitor rollout"]
```

**Before build:** pin source commit, Java 27 toolchain, build tool/plugin versions, dependency graph, and base image digests. Do not download unverified scripts from the Internet during release builds.

**During build:** use Docker secrets where needed, never copy secrets to the runtime stage. Restrict build context, use controlled caching, and never auto-update dependency lockfiles inside a release pipeline.

**Before publish:** run tests, smoke test the final image, enforce RAM/CPU limits and permissions, verify bind address, TLS/CAs, read-only rootfs, logging, SIGTERM, timeouts, and failure cases.

**Before deploy:** store SBOM/provenance, digest, toolchain version, and scan results; approve updates to base images, JDK, and dependencies.

**After deploy:** monitor readiness, error rate, p99 request latency, OOMKilled events, CPU throttling, GC, shutdown duration, and digest-based rollback capability.

Build caching is not the same as reproducible builds. If bit-for-bit reproducibility is required, run two clean builds with deterministic inputs/environments and compare artifact bytes and image metadata.

## 24. Diagnosing Common Errors

| Error / Symptom | Common Cause | Investigation Path |
|---|---|---|
| `exec format error` | Wrong architecture | Image manifest, builder/platform, and native Java binary |
| `GLIBC_... not found` | Runtime and builder differ in libc/ABI | Base OS, glibc/musl, native libraries |
| `ClassNotFoundException` | Misconfigured JAR/classpath | Artifact layout, manifest, and dependencies |
| `Module ... not found` | `jlink` runtime missing module | `--list-modules`, `jdeps`, and dynamic providers |
| `Permission denied` | UID lacks read/write access | `USER`, modes, ownership, volume mounts |
| `Read-only file system` | Library attempts to write to rootfs | `/tmp`, cache paths, bounded mounts |
| `Address already in use` | Port already bound | Port config and port mapping |
| Unreachable from host | Java bound container loopback or port unpublished | Bind `0.0.0.0`, `-p`, Service/firewall |
| OOMKilled, often exit 137 | RSS exceeded limit or killed via SIGKILL | Container events, heap/native RAM, GC, cgroup |
| Forced termination | SIGTERM did not reach Java or shutdown hung | Exec form, hook, grace period, I/O timeouts |
| TLS handshake failure | Incomplete CA/provider/module setup | Truststore, HTTPS test, security modules |
| Healthcheck fails due to missing curl | Minimal image lacks binary probe | Switch to orchestrator HTTP probes |
| Only works as root | Bad permissions/mounts | Fix narrow permissions and retest as non-root |
| Same tag, different image | Tag was overwritten | Pin digest, check registry provenance |

An **exit code alone does not fully explain the cause**: exit 137 is typically tied to `SIGKILL`, yet not always from running out of RAM; correlate with container runtime and orchestrator status/events.

### Docker Inspection Commands

```shell
docker ps
docker logs java27-health
docker inspect java27-health
docker stats java27-health
docker stop java27-health
```

If `--rm` is used, the container is removed on exit. For production apps, ship logs and metrics to centralized systems; avoid relying on `docker exec` into a shell-less image.

## 25. Pre-Release Checklist

1. **Right Java version:** runtime image actually runs Java 27 with approved patch/vendor.
2. **Toolchain:** JDK, Gradle/Maven Wrapper, plugins, and dependency versions are pinned.
3. **Image digests:** builder/runtime bases are verified; final published digest is recorded.
4. **Sufficient runtime modules:** tested TLS, JDBC, locales, logging, providers, and JNI if used.
5. **Correct ABI:** runtime matches libc, CPU architecture, and native libraries.
6. **Valid artifact:** JAR has main class, dependencies, and proper classpath layout.
7. **Multi-stage:** compilers, source, build caches, and secrets are excluded from the final stage.
8. **Non-root:** default UID/GID and cluster effective identity are non-zero.
9. **Filesystem:** runtime is read-only; writable paths are intentional and size-capped.
10. **Privileges:** not privileged, drop unnecessary capabilities, no privilege escalation.
11. **Ports:** app binds the right interface and unprivileged port; network routes are controlled.
12. **Shutdown:** JVM receives SIGTERM, draining has a deadline, never hangs indefinitely.
13. **Health:** liveness/readiness/startup probes match their intended roles.
14. **Resources:** heap + native memory fit within RAM limit; CPU tested under real quota.
15. **Observability:** stdout/stderr logs, metrics, and diagnostics without breaking security policy.
16. **Configuration:** secrets live outside the image; CAs/truststores verified.
17. **Supply chain:** vulnerability scan passed, SBOM/signing/provenance stored if required.
18. **Multi-platform:** each platform passed smoke/integration tests.
19. **Release test:** run image under production-like non-root/readonly/cap-drop conditions.
20. **Rollback:** pre- and post-deploy image digests are recorded.

## 26. Hands-On Exercises and Answers

### Exercise 1 — Choosing a Runtime

A pure Java 27 HTTP server uses only `jdk.httpserver`. Build a runtime with `jlink` and inspect the included modules.

**Suggested answer:** `jlink --add-modules jdk.httpserver --output out/java`; then run `out/java/bin/java --list-modules` and an HTTP smoke test. `jlink` pulls in dependent modules such as `java.base`.

### Exercise 2 — Non-Root UID

An image runs as root and writes logs to `/var/log/app`. How do you drop privileges while keeping logs?

**Suggested answer:** run as `USER 10001:10001`, redirect logs to stdout/stderr, or mount a volume with matching UID/GID and rotation. Never use `chmod -R 777 /`.

### Exercise 3 — ENTRYPOINT and SIGTERM

Why can `ENTRYPOINT java -jar app.jar` interfere with graceful shutdown?

**Suggested answer:** shell form executes via `/bin/sh -c`, and the shell may fail to forward signals properly to the JVM. Use `ENTRYPOINT ["java", "-jar", "app.jar"]` or a script ending with `exec java ...`.

### Exercise 4 — Network Binding

An app listens on `127.0.0.1:8080` inside the container and Docker uses `-p 8080:8080`, yet the host cannot reach it. What should you investigate?

**Suggested answer:** bind `0.0.0.0` or the appropriate container interface, and check port mappings/firewall/Service. `EXPOSE` is only metadata.

### Exercise 5 — Read-Only Rootfs

The app needs to write temp files to `/tmp`, but `--read-only` causes it to fail.

**Suggested answer:** add `--tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777`; verify data size and write permissions.

### Exercise 6 — Memory

A container has a 512 MiB limit and `-Xmx512m`. Why can an OOM kill still happen?

**Suggested answer:** heap excludes metaspace, code cache, thread stacks, direct buffers, FFM/native allocations, and GC metadata. Leave headroom, monitor RSS, and tune heap to workload.

### Exercise 7 — Dynamic Modules

`jdeps` reports a module list, yet the app fails with TLS/JDBC errors in the minimal `jlink` runtime.

**Suggested answer:** `jdeps` does not cover all reflection, `ServiceLoader`, or dynamically loaded providers. Inspect the module graph and security providers, and run integration tests on the final runtime before justifying additional modules.

### Exercise 8 — Multi-Architecture

Can you copy an Ubuntu AMD64 `jlink` runtime to Alpine ARM64?

**Suggested answer:** no; the binaries differ in CPU architecture and glibc/musl differ in ABI. Build and verify runtimes suited to each platform.

### Exercise 9 — Security Capabilities

Someone suggests `--privileged` to avoid `Permission denied` when writing a file. What should you do?

**Suggested answer:** inspect UID/GID, owner/mode, read-only mounts, and which directory truly needs write access; fix narrow permissions/mounts. Never grant broad kernel privileges just for a file write error.

### Exercise 10 — Probes

An app takes 90 seconds to start, yet a liveness check starting at 5 seconds keeps restarting it.

**Suggested answer:** configure `startupProbe` / failure thresholds, separate readiness from liveness, and verify startup duration and dependency initialization.

### Exercise 11 — Image Digests

Does pinning an image by digest automatically pull in future security patches?

**Suggested answer:** no. A digest pins immutable content. Monitor advisories, update digests via PR, scan/test, and publish a new artifact.

### Exercise 12 — Pre-Deploy Testing

Describe a smoke test for a Java 27 image running under production-like conditions.

**Suggested answer:** verify Java version and UID, run with `--read-only`, tmpfs, `--cap-drop=ALL`, no-new-privileges, RAM/CPU limits, hit health endpoints, send SIGTERM, verify logs/exit, test DNS/TLS, and validate multi-arch if applicable.

## 27. Summary

A **Java 27 container image** should contain the exact required runtime and application code, match the target platform's ABI/CPU, and run with **least privilege**. Multi-stage builds keep compilers and build caches out of the final image; `jlink` trims unnecessary modules once dynamic loading paths are thoroughly tested. Docker and Kubernetes govern process privileges, filesystems, networking, and resource limits.

Key principles to remember:

- **Build with JDK 27, run with a verified Java 27 runtime** containing the right modules.
- **Non-root and read-only by default**; grant writable mounts, capabilities, and secrets strictly as needed.
- **`EXPOSE` does not publish ports**; bind the right address and map networking in the container runtime/orchestrator.
- **Exec-form ENTRYPOINT** ensures Java receives signals; shutdown must be time-bounded.
- **Heap is not total RAM**; monitor native memory and cgroup limits.
- **Pin digests and verify the supply chain**, never relying on floating tags as reproducibility proof.
- **Test the final image under real security contexts**, not just as root on a dev laptop.

A small image is not necessarily secure; an image that starts is not necessarily operable. The goal of container packaging is the **right runtime, sufficient permissions to operate without excess privileges, and straightforward verification, deployment, and rollback**.

## References

- [Oracle Java SE 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): modular runtime creation, `--compress=zip-6`, and service module options.
- [Oracle Java SE 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): `--print-module-deps` and bytecode dependency analysis.
- [Oracle Java SE 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:MaxRAMPercentage`, `-XX:ActiveProcessorCount`, `UseContainerSupport`, and JVM diagnostics.
- [Java SE 27 API — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): HTTP example and lifecycle.
- [Java SE 27 API — HttpExchange](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): response handling and closing exchanges.
- [Docker — Multi-stage Builds](https://docs.docker.com/build/building/multi-stage/): separating builder and runtime.
- [Docker — Dockerfile Reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `USER`, `ENTRYPOINT`, `EXPOSE`, and `STOPSIGNAL`.
- [Docker — Building Best Practices](https://docs.docker.com/build/building/best-practices/): multi-stage, non-root, digest pinning, and `.dockerignore`.
- [Docker — JSON Arguments Recommended](https://docs.docker.com/reference/build-checks/json-args-recommended/): exec-form entrypoints and signal forwarding.
- [Docker — Container Run](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, tmpfs, CPU/memory, and security flags.
- [Docker — Build Secrets](https://docs.docker.com/build/building/secrets/): secrets in BuildKit.
- [Docker — Seccomp](https://docs.docker.com/engine/security/seccomp/): syscall policies.
- [Eclipse Temurin — Official Container Images](https://hub.docker.com/_/eclipse-temurin): verifying Java 27 JDK/JRE tags and OS variants.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, read-only rootfs, seccomp.
- [Kubernetes — Liveness, Readiness, Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): health probes.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, cgroup resources.
- [JEP 523 — G1 Default in All Environments](https://openjdk.org/jeps/523): HotSpot JDK 27 selects G1 as the default GC.
