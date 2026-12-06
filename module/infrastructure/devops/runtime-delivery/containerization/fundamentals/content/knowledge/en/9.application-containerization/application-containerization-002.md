# Preparing Applications to Run Properly in Containers

## Packaging Java JAR Applications Using JDK and Java Runtime Stages

Java applications usually require a JDK and a build tool such as Maven or Gradle to compile source code, run tests, and package into a JAR. At deployment time, the Java process typically only needs a compatible runtime along with the JAR and required dependencies. Docker multi-stage builds allow using one stage with a JDK to produce the artifact, then transferring the JAR to a leaner Java runtime stage. The final image does not have to carry the compiler, build cache, source code, or full development toolset.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Proper JAR packaging connects the build process with the runtime container: the artifact must be compatible with the Java version, include all dependencies, run with least privilege, and receive configuration from the deployment environment.

### 1. How Do JDK and Java Runtime Differ?

The JDK (Java Development Kit) provides development and compilation tools such as `javac`, `jar`, and `javadoc`, along with the runtime needed to run those tools. The Java runtime (commonly provided as a JRE or runtime image) focuses on executing Java applications. JRE naming and distribution depend on the Java version and vendor; since Java 9, the modular architecture and modern distributions do not necessarily provide a standalone JRE package in the legacy way.

| Component | Role | Needed in Image Running a JAR Application? |
|---|---|---|
| JDK | Compiler, toolchain, debugger, and development tools | Usually not needed once the application is compiled |
| Java runtime/JRE | JVM and runtime modules to execute bytecode | Yes |
| Maven/Gradle | Dependency resolution, compile, test, and package | Not needed in the runtime image |
| Source code | Input for compilation and testing | Usually not needed in the runtime image |
| Packaged JAR | Application artifact | Yes |
| Runtime dependencies | Libraries or files the application needs when running | Yes, if not already packaged inside the JAR |

A JDK image suits the build stage because it has the full toolset. A runtime image suits the final stage because it reduces unnecessary components. If an organization needs a specific diagnostic tool in production, consider providing it through a controlled process rather than putting the entire JDK into the release image by default.

### 2. Regular JAR vs. Executable JAR

JAR (Java Archive) is a ZIP format containing classes, resources, and metadata. Not every JAR runs directly with `java -jar`.

- **Library JAR or regular JAR:** may only contain classes and resources for other applications to use. It may lack a `Main-Class` in the manifest and thus cannot be launched as a standalone application.
- **Executable JAR:** has an appropriate entry point in the manifest and can be launched with `java -jar app.jar`.
- **Fat JAR/uber JAR:** packages the application together with its dependencies into a single artifact, commonly used for standalone service deployment.
- **Spring Boot executable JAR:** typically contains application classes, nested dependencies, and a loader to run the application via `java -jar`.

Inspect the manifest:

```bash
jar tf target/app.jar | head
unzip -p target/app.jar META-INF/MANIFEST.MF
```

An executable JAR's manifest needs the corresponding entry point. With Spring Boot, the manifest typically uses `Main-Class` pointing to the Spring Boot launcher and `Start-Class` pointing to the application class. The exact structure depends on the plugin and packaging method.

If the JAR is a thin artifact (thin JAR) and dependencies reside externally, copying only a single JAR file into the runtime image may not be sufficient. In that case, package dependencies into a fat JAR, or copy the dependencies as well and configure the classpath properly. This lesson focuses on self-contained executable JARs or JARs whose runtime dependencies are explicitly provided.

### 3. Relationship Between Build JDK and Java Runtime

The JDK used for compilation produces bytecode with a class file version corresponding to the chosen Java target. The runtime must support that bytecode version and the APIs used by the application.

Examples:

- Building with JDK 21 with the default Java 21 target usually requires Java 21 runtime or higher.
- Building with JDK 21 with `--release 17` can produce Java 17-compatible bytecode and APIs, provided dependencies are also compatible.
- Building with JDK 17 and running on a Java 21 runtime usually works, though behavior and dependency compatibility should be tested.

With Maven Compiler Plugin, the target can be explicitly declared in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`maven.compiler.release` instructs the compiler to generate bytecode and restrict APIs according to the specified Java version. Changing only the runtime image version without checking the compile target can cause errors such as `UnsupportedClassVersionError` or missing API errors at runtime.

In this lesson's primary example, the build stage uses JDK 21 and the runtime stage uses Java 21. Using the same major version is a simple, controllable choice. If you need to run on an older Java version, set the appropriate release target and test on the exact target runtime.

### 4. Multi-Stage Dockerfile for Maven and JDK 21

The example below uses a Maven image with JDK to build an executable JAR, then uses a Java runtime image to run it:

```dockerfile
# Stage 1: build the application with Maven and JDK
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Copy manifest first to leverage dependency build cache
COPY pom.xml ./
RUN mvn -B -ntp dependency:go-offline

# Copy source and build JAR
COPY src ./src
RUN mvn -B -ntp clean verify

# Stage 2: runtime containing only Java runtime and JAR
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

# Create directory and run application with unprivileged UID
RUN mkdir -p /app && chown 10001:10001 /app
COPY --from=build --chown=10001:10001 \
    /workspace/target/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The Dockerfile assumes the Maven project produces `/workspace/target/app.jar`. You can fix the artifact name in `pom.xml`:

```xml
<build>
    <finalName>app</finalName>
</build>
```

If the project generates a JAR named `${artifactId}-${version}.jar`, adjust the `COPY --from=build` path accordingly. Avoid using wildcards indiscriminately if the `target` directory contains multiple JAR files such as original, sources, or javadoc.

The `build` stage uses JDK and Maven to download dependencies, compile, run tests, and package. The `runtime` stage starts from a fresh image and copies only the JAR to run. Maven, source code, and build cache are not included in the runtime image's filesystem.

### 5. Optimizing Build Cache for Maven

`COPY` order affects cache reuse. If you copy all source code before downloading dependencies, changing a single Java file invalidates the dependency installation step cache. Copy `pom.xml` first, download dependencies, and then copy the source.

For multi-module Maven projects, dependency resolution may require the parent POM, module POMs, and `.mvn` configuration files. In that case, copy the build descriptor files before the `dependency:go-offline` step:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml ./
COPY .mvn/ .mvn/
COPY module-api/pom.xml module-api/pom.xml
COPY module-core/pom.xml module-core/pom.xml
RUN mvn -B -ntp dependency:go-offline

COPY . .
RUN mvn -B -ntp clean verify
```

Adapt the example to your actual reactor structure. If the Maven Wrapper is used, copy `mvnw`, `.mvn/wrapper`, and the required POMs, ensuring the script has execute permissions. You can use an image with Maven preinstalled to reduce setup steps.

With BuildKit, you can cache the Maven repository directory during builds:

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp dependency:go-offline
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp clean verify
```

Cache mounts allow reusing dependencies across builds on supported builders. This cache belongs to the build environment and is not copied into the runtime image.

### 6. Gradle and JDK Runtime Example

With Gradle, the build stage uses a JDK with the Gradle Wrapper to create the JAR. The runtime stage only needs the Java runtime:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY gradlew settings.gradle* build.gradle* ./
COPY gradle ./gradle
RUN chmod +x ./gradlew
RUN ./gradlew --no-daemon dependencies

COPY src ./src
RUN ./gradlew --no-daemon clean build

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN mkdir -p /app && chown 10001:10001 /app
COPY --from=build --chown=10001:10001 \
    /workspace/build/libs/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The `dependencies` command in the example illustrates the dependency resolution step and may need adjustment depending on the project's Gradle configuration. In a production Dockerfile, do not ignore failures in the dependency resolution step; use tasks and caches suited to the actual configurations required by the application. The JAR name in `build/libs` must match the actual output; `archiveFileName` can be configured in Gradle to produce a stable name.

### 7. Runtime Image: JRE, Slim, or Distroless

The runtime image should contain a compatible Java runtime and the exact OS dependencies the application needs. Choosing the smallest image is not always best.

| Option | Characteristics | When Suitable |
|---|---|---|
| Full JRE image | Has Java runtime and some OS utilities | Applications needing certificates, timezones, shell, or controlled operational utilities |
| JRE slim/minimal | Removes unnecessary packages and tools | Production environments wanting smaller size while keeping a familiar Linux environment |
| Distroless Java | Focuses on Java runtime and essential dependencies, usually no shell/package manager | Thoroughly tested applications with external debugging workflows |
| Custom runtime with `jlink` | Creates a Java runtime containing only needed modules | Deep runtime optimization when exact required Java modules can be identified |

With `jlink`, you must know the Java modules the application uses, including modules required by dependencies. A custom runtime can be smaller but easily misses modules if dependency analysis is incomplete. Run integration tests on the final image before release.

### 8. Using `jlink` to Create a Minimal Java Runtime

The JDK provides `jlink` to build a custom runtime image from Java modules. You can create the runtime in the build stage and transfer it to the final stage:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace
COPY target/app.jar /workspace/app.jar

# Illustrative example: application only needs these modules.
# The actual module list must be determined from the application and dependencies.
RUN jlink \
    --add-modules java.base,java.logging,java.naming,java.sql,jdk.crypto.ec \
    --strip-debug \
    --no-man-pages \
    --no-header-files \
    --compress=2 \
    --output /opt/java-runtime

FROM debian:bookworm-slim AS runtime
WORKDIR /app
COPY --from=build /opt/java-runtime /opt/java
COPY --from=build /workspace/app.jar /app/app.jar
ENV PATH="/opt/java/bin:${PATH}"
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The module list above is an example only. Frameworks, JDBC drivers, TLS providers, logging, XML, or other libraries may need additional modules. If a module is missing, the application may throw `ClassNotFoundException`, `NoClassDefFoundError`, or module errors at startup. Use JDK module analysis tools, test all business flows, and verify TLS certificates before releasing a custom runtime.

`jlink` fits teams capable of managing Java dependencies that want runtime optimization. For most applications, using a well-maintained JRE image is simpler.

### 9. Choosing a Base Image and Maintaining OS Compatibility

The build stage and runtime stage do not have to use the same image, but the artifact must be compatible with the final environment. Factors to verify:

- **Java major version:** the runtime must support the class file version and APIs used by the application.
- **CPU architecture:** native binaries or JNI must match `amd64`, `arm64`, or the target architecture.
- **Libc:** native libraries may depend on glibc or musl; do not assume a binary built on Alpine always runs on Debian or vice versa.
- **Native dependencies:** JDBC drivers, compression libraries, font engines, or JNI libraries may require OS packages.
- **CA certificates and timezone:** minimal runtimes may lack the CA bundle or timezone database required by the application.
- **User and filesystem:** the UID/GID must have permission to read the JAR, write to temporary directories, and access volumes as required.

To reduce risk, you can use base images from the same distribution family or Java vendor for build and runtime, choosing the JDK tag in the build stage and JRE in the final stage. Pin versions or digests according to supply chain policy and update periodically to receive patches.

### 10. Configuring Java Applications Running in Containers

Java applications typically receive configuration through environment variables, command-line arguments, or mounted files. Do not bake endpoints, passwords, or production-specific settings into the JAR.

Example Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75.0"
ENV SERVER_PORT=8080
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

`JAVA_TOOL_OPTIONS` is read by the JVM at startup, so it can be used to pass JVM options. `JAVA_OPTS` is just an ordinary variable; exec form `ENTRYPOINT` does not automatically expand `$JAVA_OPTS`. If you want to use `JAVA_OPTS`, you need a deliberate shell wrapper that forwards signals properly, or pass options through a JVM-supported mechanism such as `JAVA_TOOL_OPTIONS`.

Configuration can be overridden at run time:

```bash
docker run -d \
  --name orders-api \
  -p 8080:8080 \
  -e SERVER_PORT=8080 \
  -e SPRING_PROFILES_ACTIVE=production \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70.0" \
  orders-api:1.0
```

The `SPRING_PROFILES_ACTIVE` example suits Spring Boot applications. Environment-specific configuration values should be supplied at run time so the same image can be used across staging and production. Secrets should be mounted from a secret manager or platform secret mechanism, not placed in the Dockerfile or default image environment.

`MaxRAMPercentage` allows the JVM to size the heap according to the memory limit detected in the container. The appropriate value depends on the memory limit, native memory, thread stacks, direct buffers, and workload. Do not set the heap to consume the entire memory limit because the JVM also needs off-heap memory.

### 11. Running the Java Process Without Privileges

The runtime container should run under a non-root UID/GID when the application does not require administrative privileges. Example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
RUN mkdir -p /app /var/lib/app \
    && chown 10001:10001 /app /var/lib/app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If the application needs to write files, grant permissions only to the required writable directories or mount appropriate volumes. The root filesystem can be set to read-only in the runtime configuration, with tmpfs or volumes provided for `/tmp` and required data. Do not run a container as root merely to work around permission errors without understanding the cause.

### 12. Stop Signals and JVM Lifecycle

Using exec form:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

makes the Java process the container's main process (PID 1 in a standard private PID namespace). When Docker sends `SIGTERM` during `docker stop`, the JVM/application can receive the signal and run shutdown hooks to close connection pools, flush data, or finish tasks.

Do not launch Java in the background and let a shell exit:

```dockerfile
# Not recommended
CMD java -jar /app/app.jar &
```

When a shell is the main process and exits, the container stops even if a Java process was started in the background. If an initialization script is needed, use `exec java -jar ...` after preparation steps to replace the shell with the JVM.

Set a stop timeout appropriate for the application's shutdown duration:

```bash
docker stop --time 30 orders-api
```

If the JVM does not stop within the grace period, Docker may send `SIGKILL`. Test shutdown with in-flight requests and background tasks to determine a suitable timeout.

### 13. `.dockerignore` to Avoid Sending Unnecessary Files into the Build Context

The build context is sent to the builder. Without exclusions, the source tree might contain `target`, `.git`, logs, IDE files, or local configuration. Create `.dockerignore`:

```text
.git
.idea
.vscode
target
build
*.log
.env
.env.*
secrets/
```

Adjust the list to match the project. If the Dockerfile needs a specific build configuration file, do not accidentally exclude it. `.dockerignore` reduces context size, limits accidental secret copying, and prevents cache invalidation caused by unrelated files.

### 14. Building, Inspecting, and Running the JAR Image

Build the image:

```bash
docker build -t orders-api:1.0 .
```

Inspect the image and Java runtime:

```bash
docker image inspect orders-api:1.0
docker run --rm --entrypoint java orders-api:1.0 -version
```

Run the application:

```bash
docker run -d \
  --name orders-api \
  -p 8080:8080 \
  --restart unless-stopped \
  orders-api:1.0
```

Check status and logs:

```bash
docker ps --filter name=orders-api
docker logs --tail 100 orders-api
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' orders-api
```

Smoke tests should verify that the application starts, endpoints respond, required dependencies connect, and shutdown behaves properly. A successful `docker build` only proves the image was created; it does not guarantee the JAR runs in the final runtime image.

### 15. Common Errors When Packaging JARs with Multiple Stages

| Symptom | Common Cause | Investigation and Fix |
|---|---|---|
| `UnsupportedClassVersionError` | JAR compiled for newer Java than runtime | Check `maven.compiler.release`, class file version, and runtime major version |
| `no main manifest attribute` | JAR lacks an entry point to run via `java -jar` | Configure executable JAR or set classpath/main class properly |
| `Unable to access jarfile` | Incorrect `COPY --from` path or artifact name | Check `target`, `finalName`, and path in the runtime image |
| `ClassNotFoundException` or `NoClassDefFoundError` | Thin JAR missing dependencies or runtime missing modules | Package a fat JAR or supply required classpath/modules |
| `UnsatisfiedLinkError` | Missing native library, wrong architecture, or ABI | Check JNI dependencies, libc, and build/runtime platforms |
| HTTPS certificate errors | Runtime image lacks CA bundle or appropriate truststore | Add required CA/truststore and verify JVM config |
| `Permission denied` | Runtime UID cannot read JAR or write required directories | Use `COPY --chown`, check ownership and volume permissions |
| Final image still contains Maven/JDK | Final stage accidentally inherits build stage or copies entire workspace | Start from a fresh runtime image with `FROM` and `COPY --from` only the artifact |
| Application exits immediately | Wrong command, missing config, or startup error | Check `docker logs`, exit code, and runtime configuration |
| JVM OOM-killed | Heap and native memory exceed container memory limit | Monitor cgroup memory, tune `MaxRAMPercentage` and memory limit |
| Incomplete shutdown | Shell wrapper fails to forward signals or app ignores SIGTERM | Use exec form/`exec`, test shutdown hooks, and increase stop timeout accordingly |

### 16. CI/CD Workflow for Java JAR Containers

A pipeline can be structured as follows:

1. **Lock down Java versions:** select compatible build JDK and Java runtime; pin base image versions/digests per policy.
2. **Resolve dependencies:** use Maven/Gradle locking and manifest-based caching for consistent builds.
3. **Compile and test:** run unit tests, required integration tests, and quality checks before packaging.
4. **Create executable JAR:** verify manifest, dependencies, and artifact name.
5. **Create runtime image:** start from a fresh JRE/runtime image and copy only the JAR and needed dependencies.
6. **Configure runtime:** non-root user, non-secret default config, signal handling, and controlled writable directories.
7. **Verify final image:** check Java version, run smoke tests, scan the image, and confirm no unnecessary toolchain remains.
8. **Push image and record digest:** store version/revision metadata for artifact traceability.
9. **Deploy the same image:** supply environment-specific configuration and secrets at run time; do not rebuild just for different endpoints or log levels.

### 17. Pre-Release Checklist

- [ ] The JAR is an executable JAR, or classpath/entry point is configured properly.
- [ ] The build stage uses a JDK and build tool matching the project.
- [ ] The runtime stage uses a Java runtime compatible with the bytecode and dependencies.
- [ ] `COPY --from` copies the exact artifact without putting source/build cache into the final image.
- [ ] Native libraries, CA certificates, timezone data, and required runtime files are present.
- [ ] The image runs under an unprivileged UID/GID.
- [ ] Environment-specific configuration is supplied at run time; secrets are not in the image.
- [ ] JVM options fit the container's memory limit.
- [ ] `ENTRYPOINT` uses exec form or a wrapper that forwards signals properly.
- [ ] Startup, health endpoint, logs, graceful shutdown, and restart behavior have been tested.
- [ ] `.dockerignore` excludes local files and secrets from the build context.
- [ ] CI records the version, source revision, and digest of the released image.

Multi-stage builds enable packaging a Java JAR with a JDK in the build stage and running it with a Java runtime in the final stage. This separation keeps the compiler, Maven/Gradle, and source code out of the runtime image while providing opportunities to optimize caching, permissions, and artifact size. For reliable deployment, ensure the JAR is executable, the runtime is compatible, dependencies are complete, configuration is supplied at the right time, and the JVM handles signals and resource limits appropriately for the container environment.
