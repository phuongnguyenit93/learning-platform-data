# Lab Writing a Multi-Stage Dockerfile for a Java Application and Running as a Non-Root User

In the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter, this lab builds a Java image using a multi-stage Dockerfile and then runs the application in a runtime image as a non-root user. Learners walk through the entire workflow from project structure, Maven build, separating the build stage and runtime stage, setting filesystem permissions, running the container, checking process identity, and verifying the application works.

For **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, the objective is to understand that an image packages artifacts and dependencies, the runtime creates an isolated process, and user/group settings along with filesystem permissions determine what that process can do inside the container. Multi-stage builds separate the JDK, Maven, and source/build tools from the actual runtime image. Running with a non-root UID/GID reduces impact if the application is exploited or malfunctions. This lab uses a small Java application running an HTTP server so it can be verified with real requests; the same steps apply to existing Spring Boot or Java services.

## 1. Expected Outcomes

After completing this lab, learners will be able to:

- Explain the difference between a build stage and a runtime stage.
- Write a Dockerfile with at least two clearly named stages.
- Use the JDK/Maven to compile and package a Java application.
- Copy only the required artifacts from the build stage to the runtime stage.
- Select a runtime image with an appropriate JRE for the application.
- Create a user/group with a fixed, non-root UID/GID.
- Grant permissions only to directories the application needs to use.
- Run the Java process as the created user via the `USER` instruction.
- Inspect the effective user, logs, ports, and endpoints.
- Restrict runtime privileges using a read-only root filesystem, `tmpfs`, and dropping Linux capabilities where appropriate.
- Diagnose errors such as incorrect JAR paths, permission denied, missing runtime dependencies, or an application binding only to `localhost`.

## 2. Lab Architecture

The Dockerfile creates two stages:

1. **build:** uses Maven and the JDK to download dependencies, compile source code, run tests, and build the JAR.
2. **runtime:** uses a JRE to run the JAR. This stage creates the application user/group, prepares writable directories, and sets `USER` to a non-root UID/GID.

~~~mermaid
flowchart TD
    A["Source code + pom.xml"] --> B["Build stage: Maven + JDK"]
    B --> C["Resolve dependencies"]
    C --> D["Compile, test, package"]
    D --> E["target/app.jar"]
    E --> F["Runtime stage: JRE"]
    F --> G["Create app group/user UID 10001"]
    G --> H["Copy JAR with ownership"]
    H --> I["USER 10001:10001"]
    I --> J["ENTRYPOINT java -jar"]
    J --> K["Container process runs non-root"]
~~~

The final image contains only the runtime filesystem and the JAR copied from the build stage. Source code, Maven, the compiler, and the Maven local repository are not included in the runtime stage unless the Dockerfile explicitly copies them.

### 2.1. Why Use Multi-Stage?

If a single stage based on Maven/JDK is used, the final runtime image may carry:

- Maven and build plugins.
- The JDK compiler, debugger, and development tools.
- Source code and test sources.
- The Maven local repository.
- Intermediate files in `target`.
- Packages needed only during build time.

Multi-stage builds allow building in one stage and copying only the exact artifact to the final stage. Typical benefits include a leaner runtime image, fewer tools, and a reduced attack surface. Actual size depends on the base image, dependencies, and artifacts; multi-stage does not automatically guarantee a small image if the runtime stage still installs many unnecessary packages.

### 2.2. Why Run as a Non-Root User?

By default, if an image does not declare another `USER`, processes inside the container usually run as `root` within the container's user namespace. This user is not necessarily `root` on the host under all configurations, yet still holds elevated privileges within the namespace and filesystem granted to the container.

Running with a dedicated UID/GID helps:

- Limit the ability to modify root-owned files in the image.
- Reduce the impact of application vulnerabilities.
- Restrict write permissions on the filesystem.
- Clarify file and volume ownership.
- Support runtime policies requiring non-root execution.

Non-root execution does not replace other controls such as capability restrictions, seccomp, read-only root filesystems, network policies, and resource limits.

## 3. Preparing the Environment and Project Structure

This lab assumes Docker Engine or Docker Desktop, Docker CLI, a Maven image with JDK, and permissions to build and run images. Commands are written using Docker CLI syntax; if using PowerShell, run each command individually or use line-continuation syntax appropriate for your shell.

Create a new directory, for example:

~~~text
java-nonroot-lab/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── Application.java
~~~

The sample project uses Java 21 and Maven. The application opens port 8080 and returns a simple response to verify the container is running. If learners already have a Java application, they can keep their existing source and build configuration, as long as the artifact is generated at the exact path the Dockerfile copies.

### 3.1. Checking the Docker Daemon

~~~bash
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker context show
~~~

Confirm the Docker CLI is connected to the right daemon. On Docker Desktop, Linux containers usually run inside a Linux VM; images and containers are managed by the daemon corresponding to the current context.

### 3.2. Checking Project Java/Maven (Optional)

If Maven is installed on the development machine:

~~~bash
mvn -version
~~~

This command only helps inspect the local toolchain. The lab still builds inside the Docker build stage, so the development machine does not need JDK/Maven installed if the Docker daemon can pull the required build images.

## 4. Creating the Sample Java Application

Create `src/main/java/com/example/Application.java`:

~~~java
package com.example;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class Application {
    private Application() {
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));

        try (ServerSocket server = new ServerSocket()) {
            server.setReuseAddress(true);
            server.bind(new InetSocketAddress("0.0.0.0", port));
            System.out.println("Listening on 0.0.0.0:" + port);

            while (true) {
                try (Socket client = server.accept();
                     BufferedWriter writer = new BufferedWriter(
                         new OutputStreamWriter(
                             client.getOutputStream(),
                             StandardCharsets.UTF_8
                         )
                     )) {
                    byte[] body = "OK\n".getBytes(StandardCharsets.UTF_8);
                    writer.write("HTTP/1.1 200 OK\r\n");
                    writer.write("Content-Type: text/plain; charset=utf-8\r\n");
                    writer.write("Content-Length: " + body.length + "\r\n");
                    writer.write("Connection: close\r\n");
                    writer.write("\r\n");
                    writer.write("OK\n");
                    writer.flush();
                } catch (IOException exception) {
                    System.err.println("Request handling failed: " + exception.getMessage());
                }
            }
        }
    }
}
~~~

The application uses Java's `ServerSocket` to listen for simple HTTP requests on `0.0.0.0:8080`. Binding to `0.0.0.0` allows connections to reach the container port via port mapping. If bound to `127.0.0.1`, the application listens only on the loopback interface inside the container's network namespace, and connections from the host will typically fail to reach it.

This application is solely for lab purposes; it handles requests sequentially and is not a production HTTP server. For real applications, use an appropriate framework/server and configure graceful shutdown, timeouts, concurrency, and observability.

## 5. Creating Maven `pom.xml`

Create `pom.xml` in the root directory:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>java-nonroot-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <finalName>app</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>com.example.Application</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key points:

- `maven.compiler.release` selects Java API/language level 21.
- `finalName` names the artifact `app.jar`.
- `maven-jar-plugin` writes `Main-Class` to the manifest so it can run with `java -jar`.
- `target/app.jar` is the path the Dockerfile will copy into the runtime stage.

If using Spring Boot, configure `spring-boot-maven-plugin` and the corresponding dependencies to build an executable JAR. Verify that the `package`/`repackage` goal produces `target/app.jar` at the expected path. Do not assume every JAR built by Maven includes a `Main-Class` or can run via `java -jar`.

For multi-module projects, copy the parent POM and necessary module POMs before the dependency resolution step. The sample Dockerfile in this lab is intended for a single-module Maven project.

## 6. Creating `.dockerignore`

Create `.dockerignore`:

~~~text
.git
.idea
.vscode
*.iml
target/
build/
*.log
.env
.env.*
docker-inventory/
~~~

`.dockerignore` excludes unnecessary files from the build context. This helps:

- Reduce data sent to the Docker daemon/builder.
- Avoid copying stale artifacts from the development machine.
- Reduce cache invalidation caused by unrelated files.
- Prevent sensitive environment files or logs from entering the build context.

If the project requires a sample config file for build/test, exclude only actual secret files and do not accidentally exclude needed resources. Never use Dockerfile `COPY` to bake secrets into an image. For builds requiring credentials to fetch private dependencies, use BuildKit secret mounts and do not store credentials in `ARG`, `ENV`, or layers.

## 7. Writing the Multi-Stage Dockerfile

Create `Dockerfile` in the root directory:

~~~dockerfile
# syntax=docker/dockerfile:1

# Stage 1: build artifact with Maven and JDK
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /workspace

# Copy pom first to leverage dependency caching
COPY pom.xml ./

RUN --mount=type=cache,target=/root/.m2 \
    mvn -B dependency:go-offline

# Copy source after dependency metadata is stable
COPY src ./src

# Compile, test, and package
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B clean verify

# Stage 2: runtime needs only JRE
FROM eclipse-temurin:21-jre AS runtime

WORKDIR /app

# Create group/user with fixed UID/GID and prepare writable directories
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home \
       --home-dir /nonexistent \
       --shell /usr/sbin/nologin \
       app \
    && mkdir -p /app /tmp/app \
    && chown 10001:10001 /app /tmp/app

# Copy only the runnable artifact from the build stage
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar

ENV PORT=8080
ENV JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/app"

# From here on, the default process runs with a non-root UID/GID
USER 10001:10001

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

### 7.1. Analyzing the Build Stage

`FROM maven:3.9-eclipse-temurin-21 AS build` uses an image containing Maven and JDK 21. The `build` alias lets subsequent stages reference artifacts via `COPY --from=build`.

Copying the POM separately before source files allows the dependency-resolution layer to be reused when only source code changes:

~~~dockerfile
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 mvn -B dependency:go-offline
~~~

The `/root/.m2` cache mount keeps the Maven repository in BuildKit's cache; it is not copied into the runtime image.

Then source code is copied and built:

~~~dockerfile
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 mvn -B clean verify
~~~

`verify` runs the preceding phases in the Maven lifecycle, including tests if configured. If tests fail, the build stage stops and Docker will not produce the final image.

### 7.2. Analyzing the Runtime Stage

`FROM eclipse-temurin:21-jre AS runtime` uses a JRE instead of the JDK/Maven. Java applications need a JVM to run, but do not need a compiler in typical production environments.

Creating a group and user with fixed IDs:

~~~dockerfile
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home \
       --home-dir /nonexistent \
       --shell /usr/sbin/nologin \
       app
~~~

Numeric UID/GID values make file permissions more predictable when working with volumes or orchestration systems. The user name is `app`; processes run under UID/GID 10001.

Preparing directories and ownership:

~~~dockerfile
mkdir -p /app /tmp/app \
&& chown 10001:10001 /app /tmp/app
~~~

`/app` needs read access to the JAR; `/tmp/app` is where the JVM can write temporary files as configured.

Copying only the packaged JAR from the build stage:

~~~dockerfile
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar
~~~

The `--chown` flag sets file ownership to the runtime UID/GID. Do not copy Maven, the JDK, source code, or the entire workspace.

The `USER` instruction sets the default user when the container runs. Because `ENTRYPOINT` appears after `USER`, the Java process defaults to running under UID/GID 10001.

### 7.3. Why Use Exec Form for `ENTRYPOINT`?

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Exec form launches Java directly rather than wrapping it in an intermediate shell. This makes Java the container's main process so it receives signals directly from the runtime. Upon receiving `SIGTERM`, the application should handle shutdown properly; Docker will send `SIGKILL` after the grace period if the process does not stop.

If a wrapper script is needed, it should end with `exec java ...` to replace the shell with the application.

### 7.4. Role of `EXPOSE`

`EXPOSE 8080` is metadata describing the port the application expects to listen on. It does not publish the port to the host. When running, you need a port mapping such as `-p 8080:8080`, or equivalent network/orchestrator configuration.

## 8. Understanding UID/GID and Filesystem Permissions

The Linux kernel checks access permissions based on UID, GID, supplementary groups, mode bits, ACLs, mount options, and other security policies. Usernames are merely labels in the user/group database; the kernel primarily operates on numeric IDs.

### 8.1. Fixed UID/GID

In this lab:

~~~text
app user:  UID 10001
app group: GID 10001
~~~

Avoid picking a UID/GID already used by another user in the image or conflicting with mount conventions. On platforms with user namespace remapping, UIDs inside the container may map to different UIDs on the host.

### 8.2. `USER` Must Come After Operations Requiring Root

Operations such as installing packages, creating users/groups, and changing ownership typically require root privileges during the build. The Dockerfile performs these steps before `USER`.

After `USER`, subsequent `RUN` instructions also execute as the selected user unless another `USER` is specified. Order instructions logically so you do not have to switch back to root unnecessarily.

### 8.3. Grant Write Permissions Only Where Needed

The sample application only needs to:

- Read `/app/app.jar`.
- Write to `/tmp/app` if the JVM requires temporary files.
- Write to a specific volume if business logic persists data.

There is no need to grant write access across `/app`, `/etc`, or the entire root filesystem. If the application needs to write uploads or data, create a dedicated directory, mount a volume at the exact path, and set appropriate UID/GID and permissions.

### 8.4. `COPY --chown` vs. `chown` in `RUN`

You can set ownership during copy:

~~~dockerfile
COPY --from=build --chown=10001:10001 /workspace/target/app.jar /app/app.jar
~~~

This avoids adding an extra layer solely to `chown` the file after copying. With a default `COPY`, files are typically owned by root; user 10001 may still be able to read them if mode bits allow, but verify actual permissions.

For existing directories, `chown` can be run inside `RUN`. Avoid `chmod -R 777`; it grants overly broad permissions and masks ownership design issues.

## 9. Building the Image

From the directory containing `Dockerfile`, run:

~~~bash
docker build --progress=plain -t java-nonroot:1.0 .
~~~

`--progress=plain` displays clearer build logs to observe dependency resolution, compilation, testing, and packaging.

BuildKit is used for the cache mount syntax in the Dockerfile. Modern Docker generally enables BuildKit by default; if the environment does not support the syntax or cache mounts, check Docker Engine/Buildx and the builder configuration.

### 9.1. Observing the Stages

In the output, look for:

- The `build` stage using Maven/JDK.
- The `dependency:go-offline` step.
- The source copy step.
- The `mvn clean verify` step.
- The `runtime` stage using JRE.
- The user/group creation step.
- The step copying the JAR from the `build` stage.

If the build fails at `dependency:go-offline`, check `pom.xml`, network connectivity, the Maven registry/mirror, and dependency access permissions. If it fails at `verify`, inspect test/compiler output before editing the Dockerfile.

### 9.2. Inspecting the Newly Built Image

~~~bash
docker image ls java-nonroot
docker image inspect java-nonroot:1.0
~~~

Inspect user and command settings:

~~~bash
docker image inspect --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' java-nonroot:1.0
~~~

Output showing `User=10001:10001` confirms the image declares a non-root runtime user. This is image metadata; you should still verify the running process when the container actually starts and check whether runtime commands override the user.

### 9.3. Comparing the Build Stage and Runtime Image

~~~bash
docker image ls
docker history java-nonroot:1.0
~~~

Do not rely on a single size number alone to conclude multi-stage is optimal. Inspect layers/history and verify the runtime image does not contain Maven, the compiler, source code, or build caches.

## 10. Running the Container as a Non-Root User

Run the container:

~~~bash
docker run -d \
  --name java-nonroot \
  -p 8080:8080 \
  --memory=512m \
  --cpus=1 \
  java-nonroot:1.0
~~~

Parameters:

- `-d`: runs the container in the background.
- `--name`: assigns an easily recognizable name.
- `-p 8080:8080`: maps host port 8080 to container port 8080.
- `--memory=512m`: sets a memory limit for the lab.
- `--cpus=1`: limits CPU equivalent to one core via Docker's mechanism.
- Image reference: the newly built image.

Resource limits here are practice values; real workloads require sizing based on measurement and service requirements. If port 8080 is already used on the host, pick another host port, such as `-p 18080:8080`.

### 10.1. Checking Status and Logs

~~~bash
docker ps --filter name=java-nonroot
docker logs --tail 100 java-nonroot
~~~

Expected log message:

~~~text
Listening on 0.0.0.0:8080
~~~

If the container enters `Exited`, check:

~~~bash
docker ps -a --filter name=java-nonroot
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}}' java-nonroot
docker logs java-nonroot
~~~

Do not immediately blame non-root execution just because the container exited. Check the command, JAR path, port, exceptions, and permissions in the logs.

### 10.2. Sending an HTTP Request

On Linux/macOS:

~~~bash
curl -i http://localhost:8080/
~~~

On Windows PowerShell, call `curl.exe`:

~~~powershell
curl.exe -i http://localhost:8080/
~~~

Expected result is HTTP 200 and body `OK`. If the request fails, verify the container is `Running`, logs confirm port binding, port mapping is accurate, and the host port is not occupied.

### 10.3. Checking the Process User

Check configured user:

~~~bash
docker inspect --format 'ConfiguredUser={{.Config.User}}' java-nonroot
~~~

Check running process:

~~~bash
docker top java-nonroot
~~~

Depending on the OS and runtime, the `USER` column in `docker top` may show a name or numeric ID. You can check inside the container if the image includes the `id` command:

~~~bash
docker exec java-nonroot id
docker exec java-nonroot id -u
docker exec java-nonroot id -g
~~~

Expected output is UID `10001` and GID `10001`. If a minimal image lacks `id`, use metadata and host process listings instead of adding debugging tools to the runtime image.

### 10.4. Checking Write Permissions

Try writing to the application directory:

~~~bash
docker exec java-nonroot touch /app/should-not-write
~~~

This command is expected to fail because `/app` is not writable by the user after the artifact is copied. This is a permission check, not an image bug.

Try writing to the temporary directory:

~~~bash
docker exec java-nonroot touch /tmp/app/write-test
docker exec java-nonroot rm /tmp/app/write-test
~~~

Writing to the temp directory is expected to succeed because the directory was created and ownership was assigned to UID/GID 10001.

If the image lacks `touch` or `rm`, use a small Java utility or test through the application; do not install packages into the runtime just to run one check.

## 11. Running with a Read-Only Root Filesystem

After confirming the container runs properly as non-root, you can harden it further by locking the root filesystem as read-only and providing only a temporary writable area.

~~~bash
docker run -d \
  --name java-nonroot-ro \
  -p 18080:8080 \
  --read-only \
  --tmpfs /tmp/app:rw,noexec,nosuid,size=64m,uid=10001,gid=10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=512m \
  --cpus=1 \
  java-nonroot:1.0
~~~

Explanation:

- `--read-only`: mounts the container's root filesystem as read-only.
- `--tmpfs`: creates an in-memory temporary filesystem for `/tmp/app`.
- `uid=10001,gid=10001`: sets ownership to the runtime user.
- `noexec,nosuid`: restricts binary execution and setuid inside `tmpfs`.
- `--cap-drop=ALL`: drops default Linux capabilities added to the container.
- `no-new-privileges:true`: prevents processes from gaining higher privileges via mechanisms like setuid.
- `--pids-limit`: limits the number of processes/tasks.
- `--memory` and `--cpus`: resource limits for the lab.

The sample application only needs to read the JAR and open a socket on a port above 1024, so it needs no special Linux capabilities. The JVM uses `/tmp/app` per `JAVA_TOOL_OPTIONS`. For real applications, audit all write paths, log directories, caches, upload directories, PID files, and sockets before enabling read-only mode.

### 11.1. Verifying the Read-Only Container

~~~bash
docker ps --filter name=java-nonroot-ro
docker logs java-nonroot-ro
curl.exe -i http://localhost:18080/
docker inspect --format 'User={{.Config.User}} Readonly={{.HostConfig.ReadonlyRootfs}}' java-nonroot-ro
~~~

If the container exits, check logs to determine whether the application tried writing to an unmounted path. Do not immediately remove `--read-only` without identifying which path needed writes.

### 11.2. When Do You Need a Volume Instead of `tmpfs`?

`tmpfs` is suitable for temporary data that does not need to survive after the container stops. Business data that must persist across recreates must use a volume or appropriate external storage.

For example, if the application writes uploads to `/var/lib/app/uploads`, create the directory and assign ownership to UID 10001 in the image, then mount a volume at that exact path. Do not use `tmpfs` for data requiring persistence.

## 12. Adapting the Dockerfile for Existing Java Applications

Real projects may differ from the sample project. Before applying this pattern, identify:

- Build tool: Maven or Gradle.
- Java release/bytecode version.
- Artifact path and name.
- Executable JAR or thin JAR needing external dependencies.
- Required JRE/JDK runtime.
- Native libraries or JNI dependencies.
- Existing user and directories requiring write access.
- Ports and health endpoints.
- Runtime configuration and secrets.

### 12.1. Maven Project Producing a Spring Boot Executable JAR

If the project uses the Spring Boot Maven Plugin, the build stage can still use Maven/JDK. Ensure the plugin produces an executable JAR and `finalName` matches the copy path.

~~~xml
<build>
    <finalName>app</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

The snippet above assumes the plugin version is managed by the Spring Boot parent or dependency management. Otherwise, declare the plugin version according to your project's BOM/parent.

After building, verify:

~~~bash
ls -l target/
jar tf target/app.jar
~~~

On Windows you can use `Get-ChildItem target` to inspect artifacts. Confirm the JAR includes the launcher/dependencies according to your chosen packaging mode.

### 12.2. When the Artifact Is Not `target/app.jar`

Do not change the Dockerfile to use an ambiguous wildcard if `target` contains multiple JARs. Identify the exact output file and copy it explicitly:

~~~dockerfile
COPY --from=build --chown=10001:10001 \
    /workspace/target/catalog-service-2.4.0.jar /app/app.jar
~~~

A fixed name configured via `finalName` usually makes the Dockerfile easier to maintain.

### 12.3. Gradle Projects

With Gradle, the build stage can use a JDK image and run the Gradle Wrapper:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY gradlew settings.gradle build.gradle ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
COPY src ./src
RUN ./gradlew --no-daemon clean test bootJar
~~~

The runtime stage still uses a JRE and a non-root user:

~~~dockerfile
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --no-create-home \
       --home-dir /nonexistent --shell /usr/sbin/nologin app \
    && mkdir -p /app /tmp/app \
    && chown 10001:10001 /app /tmp/app
COPY --from=build --chown=10001:10001 \
    /workspace/build/libs/app.jar /app/app.jar
ENV JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/app"
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Adjust the JAR filename to match the actual Gradle task. For multi-module Gradle builds, copy the wrapper, settings, build scripts, and relevant module sources so dependency resolution succeeds.

## 13. Optimizing Cache and Image Size

### 13.1. Ordering `COPY` by Frequency of Change

Copying the POM before source files keeps the dependency layer cached when only Java code changes. If all source files are copied before resolving dependencies, every source edit can trigger dependency resolution again.

### 13.2. Using BuildKit Cache Mounts

`RUN --mount=type=cache,target=/root/.m2` preserves the Maven repository across builds according to the builder/cache policy. Cache mounts are not included in the runtime image.

Caches might not be shared across different builders or pipelines depending on configuration. Caching is purely a performance optimization; the build must still succeed with an empty cache.

### 13.3. Do Not Copy Build Tools into Runtime

Use `COPY --from=build` only for necessary artifacts. Avoid `COPY --from=build /workspace /workspace`, which can bring source code, intermediate `target` files, and unnecessary files into the final image.

### 13.4. Choosing an Appropriate JRE

A JRE is usually sufficient for running Java applications. If an application requires specific tools or modules, identify exact dependencies before opting for a JDK runtime.

Smaller base images can be used, but you must verify CA certificates, timezone data, locale, libc, and native dependencies. A small image missing runtime files will cause the container to fail at runtime.

### 13.5. Pinning Base Images with Control

Tags like `eclipse-temurin:21-jre` are readable but can be updated over time. In production workflows, consider pinning digests and updating deliberately to achieve both reproducible builds and security patches.

Do not pin a digest and then forget to update it. Maintain a regular process to monitor new base images, rebuild, and test.

## 14. Handling Configuration and Secrets at Runtime

Do not bake environment-specific configuration or secrets into the image if they need to change across dev, staging, and production.

Environment variables can be passed at runtime:

~~~bash
docker run -d \
  --name java-nonroot-config \
  -p 8080:8080 \
  -e PORT=8080 \
  java-nonroot:1.0
~~~

For secrets, use the platform's secret mechanism or a file mount with appropriate permissions. Never place passwords/tokens in Dockerfile `ARG`, `ENV`, command lines, or build logs.

If a config file is mounted into the container, verify user 10001 has read permission. For secret files, restrict access permissions and avoid printing contents to logs.

## 15. Troubleshooting

### 15.1. Build Cannot Find `target/app.jar`

Common causes:

- Maven build failed before `package`.
- `pom.xml` did not configure `finalName`.
- Project uses Spring Boot plugin but did not build an executable JAR.
- Artifact resides inside a submodule.
- Dockerfile copies the wrong path.

Check build logs and list artifacts after building. Fix the exact output path instead of copying a wildcard that may match multiple files.

### 15.2. `mvn dependency:go-offline` Fails

Check:

- Whether `pom.xml` is valid.
- Whether Maven Central/mirror is reachable.
- Whether proxy/certificates are configured.
- Whether private dependencies require credentials.
- Whether a multi-module project is missing parent/module POMs in the build context.

For private repository credentials, use a BuildKit secret mount per Maven/repository guidance; do not bake credentials into image layers.

### 15.3. Container Exits Immediately

~~~bash
docker ps -a --filter name=java-nonroot
docker inspect --format 'Exit={{.State.ExitCode}} Error={{.State.Error}}' java-nonroot
docker logs java-nonroot
~~~

Check the JAR, Java version, startup exceptions, occupied ports, and required environment variables. A container runs one main process; if the Java process terminates, the container transitions to `Exited`.

### 15.4. Permission Denied

Common causes:

- JAR or parent directory is not readable by UID 10001.
- Temp directory was not created or has incorrect ownership.
- Mounted volume has incompatible owner/group.
- Host bind mount has a different UID/GID.
- Read-only root filesystem is enabled while the application writes to an unmounted path.

Check `COPY --chown`, `chown`, mounts, and write paths. Grant permissions only to required directories; do not use `chmod 777` to bypass ownership determination.

### 15.5. Application Runs but Host Cannot Reach It

Check:

- App binds to `0.0.0.0`, not just `127.0.0.1`.
- `docker run` includes `-p hostPort:containerPort`.
- Container port and host port are correct.
- Host port is not occupied by another process.
- Firewall or network policy is not blocking the connection.
- Application is actually listening.

`EXPOSE` does not automatically publish ports.

### 15.6. JVM Cannot Write Temporary Files

Check `java.io.tmpdir`, directory ownership, and mounts. The lab sets `JAVA_TOOL_OPTIONS` so the JVM uses `/tmp/app`. If read-only root filesystem is enabled, you must mount `tmpfs` or a volume at that exact path.

### 15.7. Volume Is Not Writable by Non-Root User

A new named volume may be created with default ownership that does not match. Bind mounts also depend on host filesystem owner/mode and user namespace mapping.

Choose a clear ownership strategy: prepare the volume via a controlled init step, use a driver supporting UID/GID options, or configure the host path appropriately. Do not assume `chown` in a Dockerfile changes ownership of a volume mounted at runtime; mounting overlays the image directory at the destination.

### 15.8. Image Runs in One Environment but Fails in Another

Check platform, Java runtime version, libc, architecture, native dependencies, and base image digest. For multi-arch images, verify the selected platform manifest. If native modules are used, build and test for each target platform.

## 16. Hardening Assessment

| Control | How Applied | What to Verify |
|---|---|---|
| Non-root | `USER 10001:10001` | Actual process does not run as UID 0 |
| Minimal runtime image | JRE and artifact only | No unnecessary Maven/JDK/source present |
| Read-only rootfs | `--read-only` | Application does not write to root filesystem |
| Separate writable temp | `tmpfs` at `/tmp/app` | Runtime UID/GID can write |
| Drop capabilities | `--cap-drop=ALL` | Application still works without capabilities |
| No new privileges | `no-new-privileges:true` | No setuid/privilege escalation needed |
| Resource limits | CPU, memory, PIDs | Not set too low causing workload failures |
| Runtime secrets | Secret mount / platform secrets | Absent from image/layers/logs |
| Image provenance | Digest, SBOM, scan | Deployed artifact is traceable |

Do not enable every option blindly without testing the workload. An application may need to write to a specific directory or require a specific capability by design; identify the requirement, grant the minimum needed, and document the rationale.

## 17. Extended Exercises

### Exercise A: Prove Maven/JDK Are Not in the Runtime Image

- Build the image with the multi-stage Dockerfile.
- Inspect image history and filesystem.
- Verify the `mvn` command does not exist in the runtime stage.
- Compare size with a single-stage image using Maven/JDK.
- Record differences and explain what portion comes from base images, dependencies, and layers.

### Exercise B: Run with a Different UID/GID

Try changing UID/GID to `12001` in the Dockerfile. Update ownership of `/app` and `/tmp/app`, rebuild, and verify the process user. Observe the failure if ownership is forgotten.

### Exercise C: Enable Read-Only Root Filesystem

Run with `--read-only` while omitting `tmpfs`. Observe whether the JVM/application needs to write temporary files. Then add `tmpfs` at the exact path and retest. Document the difference between permission errors and read-only filesystem errors.

### Exercise D: Mount a Volume

Create a dedicated lab volume, mount it at `/var/lib/app`, and modify the application to write test data there. Check UID 10001 permissions. After recreating the container, verify the data persists.

### Exercise E: Reduce Runtime Dependencies

Try switching to another JRE base image or a smaller image. Check CA certificates, timezone, native libraries, and startup. Do not trade compatibility merely to save a few MB.

### Exercise F: Test Shutdown Signals

Send `stop` and measure how long the application takes to stop. With a framework-based application, implement a shutdown hook or graceful shutdown and verify in-flight requests finish according to policy.

## 18. Cleaning Up Lab Resources

After completing and saving results, stop and remove only the containers created by this lab:

~~~bash
docker stop java-nonroot java-nonroot-ro
docker rm java-nonroot java-nonroot-ro
~~~

If a container does not exist or was already removed, Docker may report an error for that name; check `docker ps -a` before retrying.

Remove the lab image when no longer needed:

~~~bash
docker image rm java-nonroot:1.0
~~~

Remove only images and containers carrying the lab names. Do not run `docker system prune` to clean the entire daemon. If volumes were created in extended exercises, remove lab volumes only after confirming no data needs to be kept.

## 19. Lab Completion Criteria

| Criterion | Evidence |
|---|---|
| Multi-stage build | Dockerfile has separate build and runtime stages |
| Successful build | `docker build` completes and `mvn verify` passes |
| Correct artifact | `target/app.jar` is copied from the build stage |
| Runtime uses JRE | Final stage is based on an appropriate JRE |
| Non-root user | Image `Config.User` is `10001:10001` and process verification matches |
| Filesystem permissions | JAR is readable, `/app` is not arbitrarily writable, `/tmp/app` is writable |
| Running container | Status `Running` and logs confirm server listening |
| HTTP verifiable | Request to host port returns HTTP 200 |
| Optional hardening | Read-only, `tmpfs`, drop capabilities, and `no-new-privileges` tested |
| Scoped lab cleanup | Only lab-named resources removed |

If a criterion is not met, record the command, relevant output, suspected cause, and next verification step. Do not mark complete merely because the image built; verify the container actually runs as non-root and serves requests.

## 20. Result Report Template

~~~text
JAVA MULTI-STAGE NON-ROOT LAB

Environment:
- Docker context:
- Docker Engine:
- OS/architecture:
- Buildx builder:

Application:
- Java release:
- Build tool:
- Artifact path:
- Image tag:
- Image digest:

Dockerfile:
- Build stage:
- Runtime stage:
- Runtime base image:
- USER:
- UID/GID:
- Writable paths:

Build:
- Build command:
- Maven verify:
- Build result:
- Image size:

Runtime:
- Container ID:
- Container status:
- Configured user:
- Observed process user:
- Port mapping:
- HTTP test:
- Logs:

Hardening:
- Read-only rootfs:
- tmpfs:
- Capabilities:
- no-new-privileges:
- CPU/memory/PIDs limits:

Findings:
- Issues:
- Root cause:
- Fix:
- Evidence:

Cleanup:
- Containers removed:
- Image removed:
- Lab volumes/networks:
~~~

Do not include secrets, tokens, or sensitive environment details in the report. If an item does not apply, write `N/A` instead of guessing.

## 21. Design Mistakes to Avoid

**Using a single Maven/JDK stage for production.** The runtime image carries unnecessary compilers and build tools. Separate the build and runtime stages.

**Copying the entire workspace to runtime.** This can bring source code, caches, and intermediate files into the final image. Copy only required artifacts and runtime assets.

**Placing `USER` before creating directories and copying artifacts.** Build steps may lack permissions for required operations. Prepare the filesystem and ownership, then switch `USER`.

**Creating a user without updating ownership.** The Java process runs non-root but cannot read the JAR or write to necessary directories. Check numeric UID/GID and actual mode bits.

**Running by username without understanding UID/GID.** Volumes or user namespaces rely on numeric IDs. Specify numeric UID/GID and mappings when needed.

**Using `chmod 777`.** Overly broad permissions negate the benefits of non-root. Grant only necessary permissions to the exact directories needed.

**Using shell form for the main process without checking signals.** The shell can become PID 1 and fail to forward signals as expected. Use exec form or a wrapper script with `exec`.

**Assuming `EXPOSE` opens a port.** `EXPOSE` is only metadata. Publish ports or configure networking explicitly.

**Binding the application to `localhost` inside the container.** The host cannot reach it through port mapping. Bind to an appropriate interface such as `0.0.0.0`.

**Putting secrets in build `ARG`/`ENV`.** Values can appear in metadata or image layers. Use secret mounts and inject secrets at runtime.

**Assuming applications write only to `/tmp`.** Frameworks may write logs, caches, uploads, or PID files elsewhere. Verify actual behavior before enabling read-only rootfs.

**Assuming non-root automatically protects volumes.** Volume permissions depend on owner, mode, driver, and user namespaces. Verify on actual mounts.

## 22. End-of-Lab Checklist

- [ ] Project has a Maven structure and defined artifact name.
- [ ] `.dockerignore` excludes unnecessary files and local secrets.
- [ ] Dockerfile has separate build and runtime stages.
- [ ] Build stage uses a compatible JDK/Maven image.
- [ ] Dependencies are resolved before copying source to leverage caching.
- [ ] `mvn clean verify` succeeds.
- [ ] Runtime stage uses an appropriate JRE.
- [ ] Only the JAR and required runtime assets are copied.
- [ ] User/group created with defined UID/GID.
- [ ] Required directories have appropriate ownership.
- [ ] Dockerfile places `USER` before `ENTRYPOINT`.
- [ ] `ENTRYPOINT` uses exec form.
- [ ] Java process actually runs with non-zero UID.
- [ ] Application binds to the proper interface and port.
- [ ] Container is `Running`, logs are clear, and HTTP test passes.
- [ ] Write permissions for `/app` and `/tmp/app` have been verified.
- [ ] Read-only rootfs and `tmpfs` tested where appropriate.
- [ ] CPU, memory, and PIDs limits set per workload.
- [ ] Secrets are not baked into images or logs.
- [ ] Digest/config saved for traceability of built image.
- [ ] Only lab containers/images/volumes/networks removed.

## 23. Conclusion

A multi-stage Dockerfile separates build tools from the runtime environment: Maven and JDK handle dependency resolution, compilation, testing, and packaging; the runtime stage receives only the JRE and required artifacts. This organization removes unnecessary components from the final image and clarifies the boundary between build-time and runtime dependencies.

Running an application as a non-root user requires creating a UID/GID, preparing ownership for needed files and directories, and placing `USER` before `ENTRYPOINT`. That configuration is meaningful only when the process actually runs as the intended user and the filesystem does not grant broader write permissions than required. After building, verify image metadata, process identity, logs, ports, and real requests; then test read-only root filesystem, `tmpfs`, capability dropping, and resource limits per application requirements. Completing build, runtime, and permission verification gives learners a workflow ready for Java services in containerized development and deployment environments.
