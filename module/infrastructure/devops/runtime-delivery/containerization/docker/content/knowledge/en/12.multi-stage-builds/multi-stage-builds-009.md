# Example packaging a Java application with separate build toolchain and runtime environment

When deploying a Java application with Docker, you need a **JDK** to run `javac`, `jar`, and compilation/testing tools. Yet once the application is packaged into a `.jar` file, the user-facing process typically needs only a **Java Runtime Environment (JRE/JVM)** and matching runtime libraries. Shipping the entire JDK, compiler, source code, and build cache inside the release image bloats the image, widens the attack surface, and complicates artifact management.

**Multi-stage builds** solve this by using **one stage equipped with the build toolchain** to produce and verify artifacts, followed by **a separate runtime stage** receiving only the files required to run. This is a core technique in the **Multi-stage builds** chapter of the Docker module covering Docker Engine, images/layers, Dockerfiles, BuildKit, and Compose. This lesson walks through a complete Java 21 application, covering building, verification, size measurement, caching, resource configuration, security, and deployment troubleshooting.

## 1. Why separate the JDK and JRE?

The **JDK (Java Development Kit)** provides development tools such as `javac`, `jar`, `javadoc`, and diagnostic/compilation utilities alongside the ability to run Java applications. The **JRE (Java Runtime Environment)** focuses on the JVM and components needed to execute compiled Java code. Depending on the distribution, version, and image, the exact included utilities vary.

For an application deployed solely as a JAR file:

| Requirement | In the JDK build stage | In the JRE runtime stage |
|---|---|---|
| Compile `.java` into `.class` | **Yes** — via `javac` or Maven/Gradle | Not needed |
| Package `.class` into `.jar` | **Yes** — via `jar` or build plugins | Not needed |
| Run build-time checks | Can run with JDK/test frameworks | Usually not mandatory |
| Run `java -jar app.jar` | Possible | **Yes** — this is the runtime's purpose |
| Carry source code and compiler | Needed for building | **Not needed** if only running the JAR |
| Carry runtime libraries | Depends on app | **Mandatory** for everything the app actually uses |
| Resources and security patches | Must manage JDK and build tools | Must manage JRE, OS packages, and runtime dependencies |

**Do not assume a JRE is always smaller than a JDK by a fixed percentage.** Size varies by vendor, Linux base, CPU architecture, and Java modules included in the image. Multi-stage builds primarily let you **control exactly what enters the final image**, rather than guaranteeing the smallest possible image in every scenario.

### 1.1. What happens with a single stage?

A simple Dockerfile might look like:

~~~dockerfile
FROM eclipse-temurin:21-jdk
WORKDIR /app
COPY src ./src
RUN mkdir -p classes \
    && javac --release 21 -d classes src/main/java/org/example/App.java \
    && jar --create --file app.jar --main-class org.example.App -C classes .
CMD ["java", "-jar", "app.jar"]
~~~

This image works if the sources and application are valid, yet **the final stage is also the JDK stage**: the image retains the compiler, development tools, and `COPY`-ed source code. Even if you append `RUN rm -rf src classes`, source contents from earlier layers can persist in image history. Cleaning up in a later layer **does not automatically purge earlier layers**.

With multi-stage builds, the final stage starts from an **entirely separate `FROM`** and copies only the needed artifact:

~~~mermaid
flowchart LR
    SRC["Java source code"] --> JDK["Build stage<br/>JDK 21, javac, jar"]
    JDK --> JAR["Compiled app.jar"]
    JAR --> TEST["Test stage<br/>verify artifact"]
    TEST --> RUNTIME["Runtime stage<br/>JRE 21 + app.jar"]
    RUNTIME --> CONTAINER["Production container<br/>java -jar app.jar"]
    JDK -.->|"Not copied"| OMIT["Source / compiler / build cache<br/>do not enter runtime"]
~~~

Only **intentionally copied** files and contents from the runtime base image form the final image's filesystem. BuildKit can still retain intermediate stage outputs in **build cache** to accelerate future builds; that belongs to the builder's cache area, **not inside the runtime image**.

## 2. Multi-stage architecture and key instructions

A Dockerfile can hold multiple `FROM` instructions. Each `FROM` opens a **stage** with its own filesystem and environment.

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
# Compile source, create JAR file

FROM build AS test
# Verify built artifact

FROM eclipse-temurin:21-jre AS runtime
# COPY only the JAR, run with java
~~~

In this example:

- `AS build` gives a **stage name**, enabling references like `COPY --from=build`.
- `FROM build AS test` creates a stage inheriting `build`'s output to run verification checks.
- `FROM eclipse-temurin:21-jre AS runtime` starts fresh from the JRE image and **does not inherit the build/test stage filesystems**.
- `COPY --from=test /work/app.jar /app/app.jar` transfers **only the exact artifact** from `test`'s filesystem into runtime.
- `WORKDIR`, `ENV`, `USER`, `CMD`, and `ENTRYPOINT` must be declared in the **runtime stage** to take effect in the final container.

### 2.1. Why name stages?

Docker also permits `COPY --from=0`, indexing stages starting at 0. However, adding or reordering `FROM` blocks shifts indices and hurts readability. Names such as `build`, `test`, and `runtime` state intent clearly and make Dockerfiles safer to maintain.

### 2.2. What does the final stage mean?

With `docker build -t java-demo:runtime .` and no `--target`, the builder normally exports the **final stage** as the output image—in this lesson's Dockerfile, `runtime`. Passing `--target build` explicitly outputs the build stage image for inspection or debugging.

BuildKit executes only stages inside the **dependency graph** of the target being built. If runtime copies its artifact from stage `test`, building runtime must resolve the `build → test → runtime` chain. This lets you enforce a mandatory check before copying artifacts into the release image.

### 2.3. Copying from another stage is not mounting a volume

`COPY --from=test` runs at **build time** to embed data into the output image's layers. It differs from:

- `docker run -v ...`: mounts volumes/bind mounts at container **runtime**.
- `RUN --mount=type=cache`: temporary cache area **during a build step** to speed up tooling.
- `RUN --mount=type=secret`: provides temporary secrets to a single build step without committing them into layers.
- `docker cp`: copies files to or from an **existing container**, rather than defining an image artifact.

Confusing these mechanisms leads to "runtime image missing files" or accidentally baking unwanted data into the final image.

## 3. Preparing a self-contained Java 21 application

To stay focused on the JDK/JRE boundary, the primary example uses **standard Java with zero external dependencies and no Maven/Gradle**. The application exposes HTTP `/` and `/health` endpoints, plus a `--self-test` mode for an independent test stage.

The program uses module `jdk.httpserver`, included in the full Java 21 runtime of corresponding Temurin images. If using a stripped-down `jlink` runtime or custom Java image, ensure this module remains included.

Create an empty lab directory:

~~~text
java-multistage-lab/
├── Dockerfile
├── .dockerignore
├── compose.yaml              # Created in section 8
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

This directory is an **independent hands-on project**. All image names, containers, ports, and files are for learning; never run delete/cleanup commands against other systems without confirming scope.

### 3.1. Contents of `App.java`

~~~java
package org.example;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class App {
    private App() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--self-test".equals(args[0])) {
            if (!"21".equals(System.getProperty("java.specification.version"))) {
                throw new IllegalStateException("Java 21 required");
            }
            System.out.println("self-test=PASS");
            return;
        }

        String message = System.getenv()
                .getOrDefault("APP_MESSAGE", "hello-from-java");

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", 8080), 0);

        server.createContext("/", exchange -> {
            String body = "/health".equals(exchange.getRequestURI().getPath())
                    ? "ok\n" : message + "\n";
            byte[] data = body.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, data.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(data);
            }
        });

        CountDownLatch stopped = new CountDownLatch(1);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            System.out.println("shutdown-requested");
            server.stop(1);
            stopped.countDown();
        }));

        server.start();
        System.out.println("server-ready port=8080");
        stopped.await();
    }
}
~~~

Points to understand:

- `HttpServer` is a simple HTTP utility illustrating build/deploy; **it is not a production framework** and does not replace TLS, request limits, auth, timeouts, metrics, or a load-tested server.
- `--self-test` verifies basic artifact startup/Java version readiness and exits. It is a **minimal smoke test**, not a substitute for unit/integration tests.
- `APP_MESSAGE` is a **non-sensitive** environment variable read at **container runtime**, avoiding image rebuilds when changing the message text.
- `0.0.0.0:8080` lets the app accept connections on container interfaces. Use `-p` or Compose config to publish to the host.
- The shutdown hook executes when the JVM processes an orderly shutdown request; `CountDownLatch` keeps the main thread alive until shutdown completes. When Docker sends `SIGTERM` and the JVM handles it normally, logs show `shutdown-requested`. `SIGKILL` gives the app no chance to run the hook.

**Separating the compiler from runtime does not automatically guarantee graceful shutdown.** That still depends on the application and how `ENTRYPOINT`/`CMD`/PID 1 are configured.

### 3.2. `.dockerignore`

Create file:

~~~text
.git
.gitignore
.idea/
.vscode/
target/
build/
out/
classes/
*.class
*.jar
.env
.env.*
logs/
.DS_Store
~~~

`.dockerignore` strips old build outputs, editor/Git metadata, and unneeded files from the **build context**. That prevents non-source changes from triggering needless cache invalidations and lowers the risk of accidentally `COPY`-ing sensitive files.

Because the lab `COPY`s only `App.java`, the entire repository is not sent into the build stage anyway. Never treat `.dockerignore` as a secret manager: if credentials were committed to Git, adding an ignore line does not erase them from history.

## 4. Complete Dockerfile: JDK → test → JRE

Create `Dockerfile` in the lab root directory:

~~~dockerfile
# syntax=docker/dockerfile:1

# Stage 1: JDK available for compilation and packaging.
FROM eclipse-temurin:21-jdk AS build
WORKDIR /work

COPY src/main/java/org/example/App.java \
     src/main/java/org/example/App.java

RUN mkdir -p classes \
    && javac --release 21 --add-modules jdk.httpserver \
       -encoding UTF-8 \
       -d classes src/main/java/org/example/App.java \
    && jar --create --file app.jar \
       --main-class org.example.App -C classes .

# Stage 2: verify artifact in the JDK environment.
FROM build AS test
RUN java --add-modules jdk.httpserver -jar /work/app.jar --self-test

# Stage 3: release image using only the Java runtime environment.
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

COPY --from=test --chown=10001:10001 /work/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "--add-modules", "jdk.httpserver", "-jar", "/app/app.jar"]
~~~

This Dockerfile has **three stages built from two base images**:

| Stage | Base image | Work done | Included in final runtime image? |
|---|---|---|---|
| `build` | `eclipse-temurin:21-jdk` | Copy source, run `javac` and `jar` | Only the selected JAR file copied out |
| `test` | Inherits `build` | Run `java -jar ... --self-test`; fail on non-zero exit | Does not carry JDK/source; serves solely as JAR source |
| `runtime` | `eclipse-temurin:21-jre` | Receive `app.jar`, configure user/port/ENTRYPOINT | **Yes — this is the runnable image** |

**Why `COPY --from=test` instead of `--from=build`?** So runtime depends on `test`. When building target `runtime`, BuildKit must produce `test`'s output (or reuse a valid cached test result), preventing the Dockerfile structure from skipping the smoke check. This is not a replacement for dedicated test pipelines; when source or tests change, proper testing workflows are still required.

### 4.1. Explaining key instructions

**`FROM ... AS build`**: initializes the JDK stage. Stage names make `COPY --from` readable and independent of numeric ordering.

**`WORKDIR /work`**: sets the working directory for copying/compiling. Source paths in `COPY` are relative to the **build context**; destination paths are relative to `WORKDIR`. Paths in `RUN` also resolve from `WORKDIR` unless absolute.

**`javac --release 21`**: compiles code targeting Java 21. `--add-modules jdk.httpserver` informs the compiler of the required module. `.class` files are placed under `/work/classes` matching package `org.example`.

**`jar --create --main-class org.example.App`**: creates a JAR with a manifest specifying the main class so `java -jar` knows the application entrypoint. Missing main-class metadata or a malformed JAR yields `no main manifest attribute` or `Could not find or load main class` at runtime.

**`FROM ... AS runtime`**: initializes the filesystem from the JRE image, **without inheriting the compiler or source** just because they appeared in earlier stages.

**`COPY --from=test --chown=10001:10001`**: copies the artifact and assigns ownership matching the runtime user. JARs are normally readable under default permissions too; `--chown` keeps ownership explicit under stricter filesystem policies.

**`USER 10001:10001`**: runs the app under a non-root UID/GID. This numeric user does not necessarily exist in `/etc/passwd`; Java may still require a writable temp directory or valid `HOME` depending on the app. Avoid defaulting to `USER root` at runtime merely to bypass permission issues.

**`EXPOSE 8080`**: documents the app's intent to listen on port 8080 inside the container; **does not open host ports automatically**.

**`ENTRYPOINT ["java", ...]`**: uses **exec form**, avoiding an extra shell wrapper; Java runs as the main process/PID 1 in standard Docker setups when no init wrapper is inserted. The JVM still needs proper shutdown logic for `SIGTERM`.

### 4.2. Why match the Java major version?

The build stage uses **Java 21**, and runtime also uses **Java 21**. Compiling for Java 21 while running on Java 17 triggers:

~~~text
UnsupportedClassVersionError: ... has been compiled by a more recent version
~~~

`javac --release 21` sets the output language/API level; it does not turn Java 17 into a compatible runtime. In principle, classes compiled for an older Java target can run on a newer Java runtime within compatibility bounds, yet production apps should explicitly test and align runtime versions.

For JARs with **native libraries/JNI**, OS, CPU architecture, and runtime libc must also match. Multi-stage builds **do not automatically guarantee** a binary compiled in one environment runs on a different Linux base.

### 4.3. Never copy the entire build directory

These commands **defeat** toolchain separation:

~~~dockerfile
# Avoid: copies source code, temp outputs, and caches into runtime
COPY --from=build /work /app

# Avoid: drags the full JDK into the JRE image
COPY --from=build /opt/java /opt/java
~~~

Instead copy only `app.jar`, non-sensitive config files, genuinely needed native libraries, and verified runtime resources. **Never copy secrets, `.env` files, package caches, private certificates, or build tokens into the image.**

## 5. Building and verifying individual stages

Run inside `java-multistage-lab` containing `Dockerfile` and `src`.

### 5.1. Build the runtime image

~~~bash
docker build --progress=plain -t java-multistage:lab .
~~~

BuildKit processes `build`, `test` via dependency, and then `runtime`. The first build pulls JDK/JRE base images; subsequent builds can reuse layers/caches if inputs remain unchanged.

On PowerShell, this single-line Docker command runs cleanly once Docker Desktop/Linux Engine is ready.

Success indicator: in `test` stage output you see:

~~~text
self-test=PASS
~~~

If the test step hits cache, logs may show `CACHED` instead of printing `self-test=PASS` again; do not mistake that for proof tests re-ran just now. When CI requires fresh execution, use controlled cache invalidation or a dedicated test step outside the build.

### 5.2. Build the compile stage to compare differences

~~~bash
docker build --target build -t java-multistage:builder .
docker image ls java-multistage
docker image inspect java-multistage:lab --format 'id={{.Id}} size={{.Size}}'
docker image inspect java-multistage:builder --format 'id={{.Id}} size={{.Size}}'
~~~

You will observe two **distinct** images:

- `java-multistage:builder` holds the `build` stage: JDK, source code, and compiled classes.
- `java-multistage:lab` is the `runtime` stage: JRE and the copied JAR file.

Runtime is typically smaller than builder in this lab, though **displayed sizes** do not represent incremental disk bytes used. Images can share layers/caches with existing images. Exact figures vary with base image versions and storage backends.

**Running `docker build --target test -t java-multistage:test .`** outputs an image of the test stage, not the production runtime image. Depending on `--target`, Docker exports different stages; never push build/test tags to a production registry by mistake.

### 5.3. Verify runtime has Java without the compiler

~~~bash
docker run --rm --entrypoint java java-multistage:lab -version
docker run --rm --entrypoint sh java-multistage:lab \
  -c 'command -v javac >/dev/null && echo compiler-found || echo compiler-not-in-runtime'
~~~

The second command uses the shell present in the chosen Temurin image and checks `javac` on `PATH`. Expected output is `compiler-not-in-runtime`. On distroless/minimal images lacking `sh`, use a different verification method rather than assuming the image is broken because no shell exists.

Absence of `javac` confirms tool separation for this example; **it does not prove the image is free of vulnerabilities**. You must still inspect the JRE, OS libraries, dependencies, and artifacts.

### 5.4. Inspect filesystem and image history

~~~bash
docker image history --no-trunc java-multistage:lab
docker image inspect java-multistage:lab --format '{{json .Config.Entrypoint}}'
docker image inspect java-multistage:lab --format '{{json .Config.User}}'
docker image inspect java-multistage:lab --format '{{json .Config.ExposedPorts}}'
~~~

Reading history and image config clarifies how the runtime image was constructed. `history` alone cannot definitively prove the image contains no sensitive files; inspect layer contents, what was `COPY`-ed, and how the app creates artifacts.

## 6. Running the Java container from the JRE image

### 6.1. Start the API and check HTTP

~~~bash
docker run -d \
  --name java-multistage-app \
  -p 127.0.0.1:8080:8080 \
  -e APP_MESSAGE=hello-from-docker \
  java-multistage:lab
~~~

In PowerShell, enter `docker run -d --name java-multistage-app -p 127.0.0.1:8080:8080 -e APP_MESSAGE=hello-from-docker java-multistage:lab` on one line.

Verify:

~~~bash
docker ps --filter name=java-multistage-app
docker logs --tail 30 java-multistage-app
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

In PowerShell, use `curl.exe` to avoid alias differences on some versions. Expected responses respectively:

~~~text
hello-from-docker
ok
~~~

`docker run -e APP_MESSAGE=...` alters runtime behavior **without recompiling the JAR**. This demonstrates separating **immutable artifacts** from **non-sensitive environment-specific configuration**.

### 6.2. Inspect PID 1, stop signal, and graceful shutdown

~~~bash
docker top java-multistage-app
docker stop -t 15 java-multistage-app
docker logs --tail 30 java-multistage-app
docker inspect java-multistage-app --format 'exit={{.State.ExitCode}}'
~~~

When the JVM receives and handles `SIGTERM` cleanly, logs show `shutdown-requested` before the container exits. If the app fails to stop within the timeout, Docker sends `SIGKILL`, which does not allow shutdown hooks to run.

In production, measure real API drain times, in-flight requests, database/queue connections, buffer flushing, and readiness; this lab uses only a minimal HTTP server.

Clean up the lab container:

~~~bash
docker rm java-multistage-app
~~~

If the container is still running due to environment differences, check `docker ps -a` and logs before forcing removal with `docker rm -f`.

### 6.3. Distinguish stop/start from deploying a new image

Editing `App.java`, rebuilding `java-multistage:lab`, and running `docker restart` on an **existing** container will not switch that container to the new image ID. Deployment must **create a new container** from the newly built image and verify the service.

Never treat `docker restart` as a release mechanism. With Docker Compose, `docker compose up -d --build` handles rebuilding and recreating services when images or configs change.

## 7. Size, layers, and caching in multi-stage builds

### 7.1. Why can runtime be leaner?

The runtime image starts from `eclipse-temurin:21-jre` and copies only `app.jar`. It excludes:

- `javac`, `jar`, and JDK development tools.
- `App.java`, the `classes` directory, and intermediate compiler outputs.
- Maven/Gradle tools and most build dependency caches, when projects use them.
- Source/tests/resources needed only at build time.

Keep in mind that **builder images and build caches can still occupy space in Docker Engine**. Multi-stage builds slim down the released image; they **do not automatically purge caches** on the build host.

Inspect:

~~~bash
docker image ls java-multistage
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` reports cache usage for the selected builder when supported. `docker system df` tracks Docker-managed storage, which differs from direct host measurements like Docker Desktop's VHDX file size.

### 7.2. Build cache vs. package-manager cache

In the primary `javac` Dockerfile, BuildKit reuses `COPY`/`RUN` results whenever source files and inputs stay unchanged. Editing `App.java` triggers re-running compilation and dependent steps.

In Maven/Gradle projects, there is also **package-manager cache** (e.g., Maven `~/.m2` or Gradle `~/.gradle`). BuildKit cache mounts preserve downloaded dependencies when a build/install step is invalidated, though:

- If `RUN` gets a **build cache hit**, Maven/Gradle does not run and package cache is untouched.
- When `RUN` re-executes, Maven/Gradle cache cuts down re-downloads if valid data remains in the mount.
- Cache mount contents never leak into the runtime image; only artifacts explicitly moved via `COPY --from` cross over.
- Caches are an **optimization**, not a source of truth for artifacts or long-term credentials; builds must still succeed with an empty cache.

### 7.3. Order COPY instructions to avoid needless invalidation

In real Maven apps, `pom.xml` and lock/dependency metadata change less often than Java source code. Separating them before `COPY src` lets BuildKit reuse prepared dependency layers better.

For this zero-dependency lab, copying a single source file already illustrates the principle. Avoid copying the whole repository into build early, since touching a README or test report would needlessly invalidate compilation caches.

## 8. Docker Compose: running the runtime image as a service

Create `compose.yaml` in the lab directory:

~~~yaml
services:
  java-app:
    build:
      context: .
      target: runtime
    image: java-multistage:lab
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      APP_MESSAGE: "hello-from-compose"
    init: true
    stop_grace_period: 20s
    restart: unless-stopped
    mem_limit: 256m
    read_only: true
    tmpfs:
      - /tmp
~~~

Meaning of each setting:

- `build.target: runtime` tells Compose to export **specifically the runtime stage**, avoiding build/test stages.
- `image` sets the local release tag.
- `ports` publishes the service on **host loopback**, fitting local labs that do not need external network exposure.
- `environment` sets container runtime config, **not secrets**. Passwords/tokens require dedicated secret managers or secure runtime mounts.
- `init: true` inserts a lightweight init process to forward signals and reap zombie processes; Java is no longer PID 1 directly here.
- `stop_grace_period` grants the app time for graceful shutdown.
- `restart: unless-stopped` controls container restart policy on exit; it never rebuilds images.
- `mem_limit` illustrates a container memory cap; measure real JVM heap/native memory needs rather than picking 256 MiB blindly for all apps.
- `read_only: true` makes the container root filesystem read-only; `tmpfs: /tmp` allows temporary writes when needed. Apps writing elsewhere require dedicated mounts.

Run:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 java-app
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/
~~~

`/health` should return `ok`; `/` should return `hello-from-compose`.

Test stopping and cleanup:

~~~bash
docker compose stop
docker compose logs --tail 30 java-app
docker compose down
~~~

`docker compose down` deletes project-managed containers and networks within command scope, **not named volumes by default** if added later. Never pass `--volumes` just to clean up a lab before checking whether persistent data matters.

### 8.1. Changing source code and redeploying

Edit `App.java` and run `docker compose up -d --build` to rebuild the image, reconcile the service, and recreate the container if the image or config changed. Inspect with:

~~~bash
docker compose ps
docker compose logs --tail 30 java-app
docker compose images
~~~

Distinguish a **newly built image** from an **old container**. Editing a Dockerfile does not update a running container via simple restart.

## 9. Real-world variant: Java projects using Maven or Gradle

Many Java projects rely on Maven/Gradle to resolve dependencies, compile, run tests, and package artifacts. Multi-stage builds keep the exact same core idea: **builder holds build tools + JDK**, while **runtime holds only JRE and runnable artifacts**.

### 9.1. Maven example with BuildKit cache mount

Suppose a Maven project has `pom.xml`, `src`, tests, and config outputting **a JAR literally named `app.jar`** with a proper `Main-Class` manifest or bootable JAR packaging. Illustrative Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN --mount=type=cache,id=java-m2-cache,target=/root/.m2 \
    mvn -B -ntp dependency:go-offline

COPY src ./src
RUN --mount=type=cache,id=java-m2-cache,target=/root/.m2 \
    mvn -B -ntp verify

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**This is a variant for real Maven projects, not the `javac` lab Dockerfile from section 4.** Running this Maven template verbatim requires a POM producing `target/app.jar` runnable via `java -jar`. With standard Maven, the default JAR plugin alone may omit `Main-Class` or third-party dependencies.

If the app has external dependencies and the JAR is not a **fat/uber/bootable JAR**, copying just the JAR is insufficient; package dependencies properly or copy runtime libraries into a well-defined classpath layout. Never copy `~/.m2` wholesale into the runtime image just to "have all libraries."

**`mvn verify`** in this sample executes the build/test lifecycle configured in the POM, unlike `mvn package -DskipTests`. Exactly which checks run depends on project plugins; CI pipelines still need proper test gates, network controls, flaky-test management, artifact quality checks, and dependency security reviews.

### 9.2. Gradle follows the same principles

With Gradle, builds commonly use an image with JDK + Gradle or the repository's Gradle Wrapper:

~~~dockerfile
# Conceptual example, does not replace real project configuration
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY gradlew settings.gradle.kts build.gradle.kts ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
COPY src ./src
RUN --mount=type=cache,target=/root/.gradle \
    ./gradlew --no-daemon build
~~~

A Gradle project's final stage still starts with `FROM eclipse-temurin:21-jre`, then `COPY --from=build` grabs **the exact runnable JAR**. With the Spring Boot Gradle plugin, bootable JAR names and contents differ from plain JARs. Configure explicit artifact names or copy verified exact paths rather than wildcards that could match multiple JARs (such as both plain and boot JARs).

With **Gradle Wrapper**, `gradle/wrapper/gradle-wrapper.jar` is part of the wrapper and must be managed and verified from a trusted source; do not exclude it from context and still expect `./gradlew` to bootstrap and build cleanly.

### 9.3. Targeted optimizations

| Goal | Practice |
|---|---|
| Avoid re-fetching dependencies on Java source edits | Separate `COPY pom.xml`/metadata before `COPY src` where suitable |
| Reuse dependencies when Maven/Gradle steps re-run | BuildKit `RUN --mount=type=cache` with matching path/user |
| Keep compiler/build tools out of runtime | `FROM JRE AS runtime` and `COPY --from=build` runnable artifacts only |
| Keep runtime image easy to start | Build a bootable JAR or complete classpath structure |
| Run tests before release | Wire test stage/task into runtime build or explicit CI test gate |
| Multi-architecture builds | Verify bytecode, native libraries, platform, and per-arch digests |
| Supply chain control | Pin images/dependencies, use SBOMs/scanners, build secrets, verify artifacts |

## 10. Runtime image and supply chain security

Multi-stage builds create an **artifact boundary**, yet are not a standalone security solution.

### 10.1. Keep the runtime image minimal with proper permissions

- Copy only needed **JARs and runtime resources**; keep out sources, test fixtures, extra build outputs, and package downloaders.
- Use a non-root `USER` and grant only genuinely needed permissions/mounts; `EXPOSE` is not a firewall.
- Limit writes to the container filesystem; use volumes for persistent data and tmpfs or suitable temp areas where needed.
- Inspect which OS libraries and JVM modules reside in the JRE image; a leaner runtime does not guarantee zero vulnerabilities.
- Configure appropriate CPU/RAM/PID limits. The JVM allocates heap, native memory, thread stacks, metaspace, and JIT code cache; **container memory limit is not equal to JVM heap limit**.

### 10.2. Never put secrets into build layers assuming runtime is safe

Multi-stage builds prevent runtime from automatically inheriting builder files, yet:

- If a token enters an image layer or cache of the **build stage**, it can still persist in build caches, intermediate artifacts, or CI logs even when never copied to runtime.
- If a copied artifact embeds a token or sensitive config file, the token reaches runtime anyway.
- `ARG` and `ENV` are unsafe mechanisms for passing build secrets.
- Use **BuildKit secret mounts** for private dependencies and SSH mounts where appropriate, alongside access controls for logs, caches, and builders.
- For secrets the app **needs at runtime**, use dedicated runtime secret mechanisms; never bake them into JARs or Dockerfiles.

For instance, a Maven step needing custom private settings can follow this idea (not directly runnable without a valid file):

~~~dockerfile
RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml,required=true \
    --mount=type=cache,id=java-m2-private,target=/root/.m2/repository \
    mvn -B -ntp verify
~~~

Secret mounts do not commit settings files into image layers; cache mounts retain downloaded dependencies. Still, if build scripts write secrets into output artifacts/logs, or cache repositories have loose permissions, exposure risks remain. Grant secrets only to the exact stages/steps requiring them.

### 10.3. Pin images and rebuild under control

Tags like `eclipse-temurin:21-jdk` or `eclipse-temurin:21-jre` work nicely in labs, yet **tags mutate**. In production, verify and pin base image digests per platform/release cycle, lock dependencies, and schedule JDK/JRE upgrades to pick up security patches.

Never pin the two stages to incompatible runtimes; verify Java versions, OS package/native compatibility, and image architectures. With private registries, enforce provenance, SBOMs, vulnerability scanning, and image pull access controls.

### 10.4. Multi-stage does not replace application testing

A test stage running `--self-test` only verifies the JVM launches a trivial branch. A full release pipeline may also need:

1. Appropriate unit and integration tests.
2. API/healthcheck verification against a container started from the runtime image.
3. Dependency/SBOM analysis and image vulnerability scanning.
4. Verification of user permissions, mounts, networks, and secrets configuration.
5. Testing graceful shutdown, JVM memory sizing, and rollback.
6. Exporting images with verifiable digests/versions for traceability.

## 11. Common issues when adopting multi-stage builds

| Symptom | Common cause | Diagnosis / resolution |
|---|---|---|
| `COPY --from=build ...` reports file not found | Wrong output path from `javac`, `jar`, Maven/Gradle; wrong stage name | Verify `WORKDIR`, output path, stage naming, and actual artifact |
| `no main manifest attribute` | JAR lacks `Main-Class` | Use `jar --main-class` or configure bootable/executable JAR plugin |
| `ClassNotFoundException`/`NoClassDefFoundError` | Missing copied runtime dependencies or wrong main class/classpath | Package a bootable JAR or complete lib/classpath directory |
| `UnsupportedClassVersionError` | Builder used newer Java than runtime | Align major versions or compile with `--release` and test runtime |
| `Module jdk.httpserver not found` | Custom `jlink`/minimal JRE lacks module | Add module or choose a Java runtime containing it |
| Runtime image still has `javac` | Final stage is still a JDK image, or whole JDK was copied | Check final `FROM`, `docker image inspect`, `docker run --entrypoint ...` |
| Docker build passes test stage without printing `self-test=PASS` | BuildKit reused cached test stage result | Check `CACHED`; for live execution, run CI tests or invalidate cache intentionally |
| Container unreachable on host port | Missing `-p`, app bound to container loopback only, wrong port, or crashed | `docker ps`, `docker logs`, `curl` right address/port |
| Running as UID 10001 fails with `permission denied` | Wrong copied file permissions or app writes to forbidden directory | `COPY --chown`, proper mounts/permissions; avoid reverting to root |
| Read-only runtime crashes the app | JVM/app writes cache/temp/logs to root filesystem | Provide `tmpfs` or writable volume, set temp path and stdout logging |
| `docker compose restart` still runs old code | Existing container uses prior image; restart does not recreate | Run `docker compose up -d --build` and inspect container/image IDs |
| Runtime image larger than expected | Large JRE base, bloated dependencies, unoptimized artifact | `docker image ls`/`history`, selective multi-stage copy, inspect packages |
| Builder cache fills disk even with small runtime image | BuildKit retains intermediate snapshots/dependency caches | `docker system df`, `docker buildx du`, and controlled garbage collection |
| Built on amd64 fails on arm64 runtime | Native artifact mismatches platform; wrong base architecture | Check `--platform`, native libs/JNI, multi-arch manifests, and builder |
| Build needs private repo secret yet token leaks | Passed token via `ARG`/`COPY` or printed to logs | Use BuildKit secret mounts, inspect outputs/caches, revoke exposed token |

### 11.1. Investigation sequence when the final image fails to start

1. **Did the build create the JAR?** Target `--target build`, check exit codes and `jar`/Maven outputs.
2. **Does the JAR have a main class and compatible bytecode?** Check manifest and Java version; fix packaging if dependencies are missing.
3. **Does the runtime stage copy from the right path?** Verify stage name and `COPY --from=...`; confirm the artifact actually exists.
4. **Is `ENTRYPOINT` right?** Check `docker image inspect ... .Config.Entrypoint` and logs.
5. **Are there user/permission errors?** Inspect owner, permissions, read-only rootfs, and writable paths.
6. **Are ports and networks right?** Distinguish `EXPOSE` from `ports`/`-p`; inspect logs and HTTP health.
7. **Is an old image/container still running?** Compare image IDs and how Compose recreates containers.
8. **Are JVM resources sufficient?** Inspect memory, CPU, thread count, OOM flags, and exit codes rather than bumping heap blindly.

## 12. Comprehensive exercise and completion criteria

**Scenario:** a team has a Java 21 application running on Docker Compose. Their current Dockerfile uses a JDK both to compile and run inside the same image, leaving source code and unnecessary tools in runtime. After switching to a JRE, the app breaks due to copying the wrong JAR path, and the pipeline does not test whether the image actually starts.

Complete the following steps:

| Step | Evidence | What to explain |
|---|---|---|
| 1 | Diagram `build`, `test`, and `runtime` stages | Why doesn't the runtime stage automatically inherit the builder's filesystem? |
| 2 | Build the Java image per section 4's Dockerfile | Where do `javac` and `jar` run, and which command moves the JAR across stages? |
| 3 | Build `--target build` and the runtime image | Why do the two targets differ in contents and size? |
| 4 | Verify test stage prints `self-test=PASS` | Why does test depend on build, and what does a cache hit mean? |
| 5 | Run runtime container, test `/` and `/health` | How do `EXPOSE`, `-p`, and the app's bind interface differ? |
| 6 | Stop container and check shutdown logs | How do ENTRYPOINT, PID 1, and graceful stop impact operations? |
| 7 | Run via Compose with `init: true` and read-only root | Why configure permissions, tmpfs, and RAM/JVM limits? |
| 8 | Edit code, rebuild, and recreate container | Why doesn't restarting the old container apply the new JAR? |
| 9 | Sketch a Maven/Gradle variant with cache mounts | How to copy only a runnable JAR without shipping Maven/Gradle to runtime? |
| 10 | Perform artifact and image security review | How are secrets, SBOMs, digests, dependencies, non-root users, and access controlled? |

**Self-assessment questions:**

- **Is a JDK required in the runtime image solely to run a standard JAR?** Usually no; an appropriate JRE suffices unless the app needs extra JDK tools/modules at runtime.
- **Does `COPY --from=build` run at build time or container runtime?** At build time; it embeds contents into the resulting image, rather than mounting a runtime volume.
- **Why isn't `RUN rm -rf src` in the final layer of a single-stage image equivalent to multi-stage?** Source may persist in earlier image history layers; starting runtime from its own `FROM` avoids carrying builder layers at all.
- **What if the runtime image copies only `app.jar` yet lacks external libraries?** Package a self-contained JAR or copy matching runtime libraries/classpath, rather than tweaking `ENTRYPOINT` alone.
- **Why can a Java 21 compiler and Java 17 runtime be incompatible?** Bytecode/APIs require a matching JVM; target Java versions must be aligned and tested.
- **Does building the test stage guarantee tests re-executed during the current build?** Not necessarily; the builder may have reused cached test-step results.
- **Does a lean runtime image mean the Docker host holds zero build cache?** No. Build caches and intermediate stages can remain stored separately in the builder.
- **Why use a non-root UID?** To restrict container process privileges; mounts, capabilities, networks, and secrets still require oversight.
- **Does changing `APP_MESSAGE` require rebuilding the image?** No. It is runtime configuration passed at container creation.
- **When must you recreate a container?** Whenever applying a new image/JAR or modified container creation config, instead of simply starting/restarting an existing container.

From this example, remember the rule: **"build with a capable toolchain, ship with a purpose-fit runtime."** Multi-stage builds cleanly divide JDK/compilers/tests from the JRE and runnable artifacts; BuildKit speeds rebuilds with cache reuse, while Docker Compose and Docker Engine handle configuration, monitoring, and container replacement in deployment. Combined with testing, proper secret injection, JVM resource sizing, and image verification, you achieve a leaner, more predictable, and safer Java packaging workflow for operations.
