# Distinguishing Java Packaging, Container Image Creation, and Deployment

Taking a Java application from a developer's machine to a running environment involves multiple steps. First, source code is compiled and packaged into an artifact such as a JAR or WAR. Next, the artifact can be placed alongside its runtime, libraries, and required configuration to build a container image. Finally, that image runs in a target environment with the right configuration, networking, resources, data, and operational policies.

These three tasks are related, yet they do not replace one another:

- **Java packaging:** creates an artifact from source code and resources, such as a JAR or WAR.
- **Container image creation:** builds a runnable image containing a filesystem, runtime, and application, usually described by a Dockerfile or buildpack.
- **Deployment:** delivers an image/artifact version into a target environment, configures how it runs, and manages the application's lifecycle.

```text
Source code + dependencies + build config
                 |
                 v
          Build / Packaging
                 |
                 v
           JAR or WAR
                 |
                 v
       Container image build
       (runtime + app + metadata)
                 |
                 v
          Image registry
                 |
                 v
       Deployment to environment
                 |
                 v
     Container runs and is operated
```

For example, `my-app-1.0.0.jar` is a Java artifact. A container image can contain that JAR along with a Java Runtime and launch command. Upon deployment, the container platform creates instances from the image, injects environment variables, allocates resources, configures networking, and monitors application health.

Understanding the boundaries between these steps tells you where to fix failures: compile errors belong to the build, missing runtime dependencies may belong to packaging/image creation, while database connection failures or missing secrets usually belong to deployment configuration and the runtime environment.

## 1. What Products Does Java Packaging Create?

Packaging turns compiled outputs and resources into an artifact formatted for the next stage. Build tools like Gradle or Maven coordinate compilation, resource processing, testing, and archive creation.

Common formats:

| Artifact | Typical Contents and Purpose |
|---|---|
| JAR | Java classes, resources, and metadata. Can be a library or an application. |
| Thin JAR | Application/library JAR without embedding all external dependencies; dependencies are supplied separately. |
| Fat/Uber JAR | Archive containing the application and bundled dependencies or nested JARs loaded by a specialized loader. |
| Executable JAR | JAR with a launch mechanism, such as manifest `Main-Class` or a framework-provided loader. |
| WAR | Web application bundle following Servlet conventions, usually deployed to a compatible servlet container or application server. |
| EAR | Enterprise Java application bundle targeting application servers supporting EAR. |

Not every JAR runs via `java -jar`. A library JAR may only hold classes for other applications and have no `Main-Class`. Likewise, a WAR is normally deployed into a web/application server rather than run like a plain JAR application.

### Thin JARs and Dependencies

A Thin JAR typically holds only the module's classes and resources. External dependencies live in repositories or a separate directory. At runtime, the JVM must locate both the application JAR and all runtime libraries via the classpath, manifest, or launch script.

Example distribution:

```text
my-app/
├── bin/
│   └── my-app
└── lib/
    ├── my-app-1.0.0.jar
    ├── http-client.jar
    └── json-core.jar
```

Thin JARs keep libraries separate, make dependencies easy to inspect, and align with repository models. However, the publisher must ensure the `lib/` directory is complete and the classpath is configured accurately.

### Fat/Uber JARs

A Fat JAR bundles application classes and dependencies into one archive or uses a custom layout with a special loader to read nested JARs. This is convenient when a single easily distributable application artifact is desired.

Bundling dependencies may require handling duplicate resources, `META-INF/services`, JAR signatures, licenses, and library metadata. Never unpack all JARs and arbitrarily overwrite colliding files.

### JAR vs. WAR

JARs fit Java libraries, standalone applications, or framework executable JARs. WARs package web applications in a structure understood by servlet containers. For traditional WARs, the server runtime provides the Servlet API and services the application needs; do not mistakenly include container-provided APIs inside the bundle as ordinary libraries.

Choosing JAR or WAR depends on how the application launches and the target environment. That decision belongs to the packaging layer, before deciding on physical or container deployment.

## 2. Building Artifacts with Gradle and Maven

### Gradle

With the Java plugin, the `jar` task builds a JAR from `main` source set outputs:

```shell
./gradlew clean test jar
```

On Windows:

```powershell
.\gradlew.bat clean test jar
```

The JAR typically lands in `build/libs/`. Filenames depend on project name, version, and archive settings.

If the project uses the Application plugin, you can declare the main class and create a distribution holding the JAR, runtime dependencies, and scripts:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'com.example.app.Main'
}
```

Tasks `installDist`, `distZip`, or `distTar` produce a distribution layout with `bin/` and `lib/`. This is a runnable Java application package; it is not yet a container image.

If the project uses a framework plugin—such as one creating an executable JAR—the packaging task may differ from `jar`. Check the project's actual tasks and outputs rather than assuming every project produces the same archive type.

### Maven

Maven uses lifecycles to execute required steps. For a JAR-packaged project:

```shell
mvn clean verify
```

The `package` phase builds the JAR; `verify` runs verification steps bound to the lifecycle. Artifacts usually reside in `target/`.

In `pom.xml`, the artifact type is specified by `packaging`, for example:

```xml
<packaging>jar</packaging>
```

or:

```xml
<packaging>war</packaging>
```

The matching Maven plugin produces an archive per project packaging and configuration. When using the Spring Boot Maven Plugin, a dedicated task/goal may produce an executable JAR distinct from the plain JAR.

### Inspecting the Artifact Before Moving On

Before building an image, verify:

- The build finished and required tests ran.
- The artifact has the expected name, version, and format.
- The entry point is valid if the artifact runs standalone.
- Runtime dependencies are embedded or supplied according to the chosen model.
- Required resources exist inside the JAR/WAR or distribution.
- The artifact traces back to its commit, version, and build configuration.

Use `jar tf` to list JAR contents and inspect `META-INF/MANIFEST.MF`. For WAR artifacts, inspect `WEB-INF/classes`, `WEB-INF/lib`, and related metadata.

## 3. What Is a Container?

A container is an application process running in an OS-level isolated environment with its own filesystem, process namespace, network namespace, and resource limits managed by the container platform. Containers share the host kernel, so they are not full virtual machines with separate kernels.

Concepts to distinguish:

- **Image:** an immutable content-addressed template containing a filesystem and metadata used to create containers.
- **Container:** a running or created instance based on an image.
- **Registry:** storage and distribution service for images by name/tag/digest.
- **Runtime:** component on a host or node responsible for creating and managing containers, usually via a container engine/runtime.
- **Orchestrator:** system coordinating multiple containers—such as Kubernetes—handling replicas, scheduling, health checks, and updates.

A Java image typically contains:

1. A base filesystem and required system libraries.
2. A Java Runtime (JRE), or a JDK if the app needs development tools at runtime.
3. The JAR/WAR or application files.
4. An entry point or command to launch the app.
5. Metadata such as working directory, default user, documented ports, and default environment variables.

An image does not bundle everything an application needs across every environment. Databases, message brokers, secrets, persistent data, DNS, and external services are normally supplied at deployment time.

## 4. How Does a Container Image Differ from a JAR?

A JAR is a Java artifact. A container image is an OS/runtime-level packaging unit capable of instantiating containers. An image can contain one JAR, multiple JARs, scripts, a runtime, and system files.

| Criterion | JAR/WAR | Container Image |
|---|---|---|
| Scope | Java code and application resources | Filesystem, runtime, application, and execution metadata |
| Runtime | JVM must already exist in the runtime environment | Can bundle the Java Runtime inside the image |
| System dependencies | Usually supplied by the environment | Can be installed/copied into the image at build time |
| Environment configuration | Can be passed when launching the app | Usually injected via env vars, mounts, or secrets when running container |
| Deployment unit | Java artifact | Image distributed by a registry |
| Execution requirements | Needs a compatible JVM and classpath | Needs a compatible container runtime/orchestrator |
| Immutability | Release artifacts should be immutable | Images should be identified by digest and released immutably |

A container image does not replace the JAR in the development lifecycle. Java artifacts can still be tested, stored in an artifact repository, used as inputs to image builds, and distributed in different ways.

## 5. Dockerfile: Describing How to Build an Image

A Dockerfile is a set of instructions describing image layers and metadata. A simple example using a prebuilt JAR:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

COPY build/libs/my-app-1.0.0.jar /app/app.jar

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Meaning:

- `FROM` selects a base image containing Java Runtime 21.
- `WORKDIR` sets the default working directory inside the image.
- `COPY` puts the built artifact into the image.
- `EXPOSE` documents the port the application expects to listen on; this instruction does not publish the port to the host.
- `ENTRYPOINT` declares the container's main process using exec form, allowing the JVM to receive OS signals directly without an unnecessary shell wrapper.

Build the image from the directory containing the Dockerfile:

```shell
docker build -t example/my-app:1.0.0 .
```

Run a container and map the port:

```shell
docker run --rm -p 8080:8080 example/my-app:1.0.0
```

`-p 8080:8080` maps host port 8080 to container port 8080. The application must actually bind to the appropriate interface inside the container—usually `0.0.0.0`—for external connections to reach it.

`docker build` builds an image. `docker run` creates and starts a container from an image. Those two operations represent two distinct stages.

## 6. Build the Artifact First or Build the Image Directly?

Two common patterns exist:

### Model A: Build the Artifact First, Then Build the Image

```text
Source code
    |
    v
Gradle/Maven build
    |
    v
JAR/WAR artifact
    |
    v
docker build
    |
    v
Container image
```

Advantages:

- Java artifacts can be tested and stored independently before building images.
- The same artifact can feed multiple deployment formats.
- Separates Java build concerns from container packaging.
- Easy to trace artifacts and images when storing checksums/metadata.

This model usually suits CI/CD pipelines that already use an artifact repository.

### Model B: Multi-Stage Build

A Dockerfile can perform both the Java build and runtime image creation. An early stage uses a JDK and build tool; the final stage keeps only the runtime and artifact.

Example with the Gradle Wrapper:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY gradlew .
COPY gradle ./gradle
COPY settings.gradle build.gradle ./
COPY src ./src

RUN chmod +x gradlew && ./gradlew --no-daemon clean test jar

FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --from=build /workspace/build/libs/my-app-1.0.0.jar /app/app.jar

USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This example assumes a fixed artifact name `my-app-1.0.0.jar`, no extra build files, and a `jar` task producing a JAR runnable via `java -jar`. If the project uses a different executable task, has external runtime dependencies, or needs extra configuration files, adjust the build stage and copied files accordingly.

The `build` stage holds the JDK and compilation tools. The final stage receives only the JAR from the prior stage and uses a JRE/runtime image. Because Docker retains only the final stage's filesystem in the resulting image, the compiler and build caches stay out of the runtime image.

### Benefits of Multi-Stage Builds

- Shrinks runtime image size and reduces installed tools.
- Keeps source code, build caches, and unnecessary JDK tools out of production images.
- Keeps both build and runtime definitions in one Dockerfile.
- Supports separate stages for testing, artifact creation, or final image assembly.

Multi-stage builds do not automatically guarantee build reproducibility. You still need to pin base image versions, Gradle/Maven, plugins, dependencies, and control input sources.

## 7. Choosing a Java Base Image

The base image provides the minimal OS and Java runtime needed. When choosing an image, evaluate:

- **Java version:** must match the bytecode and APIs used by the application.
- **JDK vs. JRE:** runtime images usually need only a JRE; an app may need a JDK if it invokes tools like `jcmd`, runtime compilation, or native tooling.
- **Size:** smaller images reduce pull times and storage footprint.
- **OS and libc:** some native libraries require a compatible environment.
- **Security updates:** base images must receive regular updates and vulnerability scans.
- **CPU architecture:** images must support `amd64`, `arm64`, or your deployment nodes' architecture.
- **Source provenance:** prefer official images or organization-approved sources.

Do not pick an image solely because it is the smallest. Overly stripped images may lack CA certificates, timezone data, fonts, a shell, or native libraries needed by the application. Test the application on the exact target image.

### Java Versions Must Match

Suppose the application is compiled with JDK 21 while the runtime image only has Java 17. If the artifact uses Java 21 bytecode or APIs, startup will fail. Pick a compatible runtime or configure the compiler/toolchain to target the matching bytecode level.

### JDK in Build Stage, JRE in Runtime Stage

A common pattern:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
# Compile and package application

FROM eclipse-temurin:21-jre
# Only run the artifact
```

This separates build tools from the execution environment. For native apps or special requirements, runtime choices may differ.

## 8. Configuring the Application at Image Build vs. Deployment Time

A core principle is never hard-coding environment-specific configuration into shared artifacts or images. The image should hold the program and safe defaults; settings that vary across development, staging, and production should be passed at runtime.

Examples of environment-specific settings:

| Setting | Development | Production |
|---|---|---|
| Database host | `localhost` or dev service | Production DNS/service endpoint |
| Log level | `DEBUG` | `INFO`/`WARN` per policy |
| Connection pool size | Small | Sized for load and DB limits |
| Secrets | Local/dev secrets | Secret manager or deployment platform |
| External API endpoint | Sandbox | Production endpoint |

### Environment Variables

Java applications can read configuration from environment variables:

```java
String portValue = System.getenv().getOrDefault("APP_PORT", "8080");
int port = Integer.parseInt(portValue);
```

In Docker:

```shell
docker run --rm \
  -e APP_PORT=8080 \
  -p 8080:8080 \
  example/my-app:1.0.0
```

Environment variables fit non-sensitive configuration or references to secrets. Avoid writing real passwords in a Dockerfile using `ENV`, because those values can appear in image metadata or layers.

### Secrets and Sensitive Data

Secrets such as database passwords, API tokens, private keys, and credentials must never be copied into images or committed to repositories. Use the runtime platform's secret mechanism, a secret manager, or mounted files with restricted permissions.

For instance, a container can read secrets from a runtime-mounted file. Exact mounting mechanisms depend on Docker Compose, Kubernetes, or the deployment platform. Restrict read permissions, manage rotation/lifecycle, and never log secrets.

### Persistent Data

A container's internal filesystem can be discarded when the container is recreated. Data that must persist—such as database files, uploads, or state—belongs in a database, object storage, or an appropriate persistent volume. Never treat a container's writable layer as durable storage.

## 9. Building Secure and Operable Images

Container images are part of the software supply chain. Key practices:

- Use maintained base images updated regularly.
- Prefer smaller runtime images that still retain required certificates, timezones, and libraries.
- Run the application as a non-root user whenever possible.
- Keep compilers, package managers, source code, and unneeded credentials out of runtime images.
- Restrict copied files with `.dockerignore`.
- Do not use the `latest` tag as the sole identifier for production releases.
- Scan images and dependencies, archiving scan results alongside builds.
- Attach metadata such as version, commit SHA, and build timestamp where appropriate.
- Build images from identified, tested, traceable artifacts.
- Use image digests when guaranteeing exact deployed contents.

### `.dockerignore`

A `.dockerignore` file excludes unneeded files from the build context. Example:

```text
.git
.gradle
build
target
.idea
*.iml
*.log
.env
```

This list must match your Dockerfile. If the Dockerfile copies a prebuilt JAR from `build/libs/`, do not ignore all of `build/` under the build-artifact-first model. Conversely, if a multi-stage Dockerfile builds from source, ignore stale build outputs from the context to avoid sending unnecessary files.

`.dockerignore` does not replace `.gitignore`; they serve different scopes. `.gitignore` controls what Git tracks, whereas `.dockerignore` controls what gets sent to the Docker build context.

### Running as a Non-Root User

Example in a Dockerfile:

```dockerfile
RUN useradd --system --uid 10001 appuser
USER 10001
```

User-creation commands depend on the base image; Alpine-based images may use different tools. Before switching to a non-root user, verify the application, log, and temp directories have appropriate permissions.

### Shutdown Signals and the Main Process

Use exec form for `ENTRYPOINT`:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This makes the JVM the container's main process (PID 1) so it receives shutdown signals directly. When the application receives `SIGTERM`, it should stop accepting new requests, finish in-flight work within the grace window, and close resources.

If launching through a shell script, the script should use `exec` to replace itself with the JVM or explicitly forward signals. A PID 1 process that fails to handle signals properly may be killed abruptly when the platform replaces instances.

## 10. Building, Tagging, and Pushing Images to a Registry

Once you have a Dockerfile and artifact, build the image:

```shell
docker build -t registry.example.com/team/my-app:1.0.0 .
```

Tags typically include registry, namespace/repository, and version label. Example:

```text
registry.example.com/team/my-app:1.0.0
```

Tags help humans identify versions. However, a tag can be moved to point to a different image if the registry allows overwriting. A digest is a content-based identifier suitable for pinning the exact deployed image.

Authenticate with the registry via an organization-approved mechanism, then push:

```shell
docker push registry.example.com/team/my-app:1.0.0
```

In CI, supply credentials via pipeline secrets or short-lived identities. Never put tokens on command lines recorded in logs or inside Dockerfiles.

### Release Tags and Commit Tags

A pipeline can apply multiple tags to the same image:

```text
my-app:1.0.0
my-app:git-a1b2c3d
```

Version tags help users and operations. Commit tags trace the image back to source. If using tags like `latest`, treat them as mutable convenience labels, never as proof that a running image matches a specific release.

### Image Digests

After pushing, the registry provides a digest of the form:

```text
registry.example.com/team/my-app@sha256:<digest>
```

Deploying by digest identifies the exact image content. Pipelines can keep tags for human readability and digests for deployment, auditing, or rollback.

## 11. What Is Deployment?

Deployment is the process of placing an artifact or image into a target environment and making the application ready to serve work. It involves many decisions beyond building the image:

- Which image and version/digest to run.
- How many instances/replicas to run.
- Allocating CPU, memory, and resource limits.
- Supplying configuration, secrets, and environment profiles.
- Configuring ports, service discovery, DNS, and ingress/load balancers.
- Connecting databases, queues, caches, and external services.
- Configuring health/readiness probes and restart behavior.
- Rolling out updates, tracking progress, and rolling back when needed.

A single image can be deployed across multiple environments by changing runtime configuration. For example, the exact image `my-app@sha256:...` can run in staging and production with different database endpoints, secrets, resource limits, and replica counts.

### Common Environments

| Environment | Purpose |
|---|---|
| Local development | Running the app on a developer's machine for development and debugging. |
| Test/CI | Automated testing, image checks, and integration verification. |
| Staging | Production-like environment to validate before release. |
| Production | Serving live users or real workloads. |

Never build different images merely because each environment has a different database URL. Keep the image identical and supply environment settings at deployment time, unless a genuine technical difference requires a separate artifact/image.

## 12. Running a Single Container vs. Multi-Instance Deployment

To test an image locally:

```shell
docker run --rm \
  --name my-app \
  -p 8080:8080 \
  -e APP_ENV=local \
  registry.example.com/team/my-app:1.0.0
```

This creates a container named `my-app`, maps the port, and passes an environment variable. It works for basic testing, though it lacks orchestration for multi-instance production workloads.

When an application needs a database or companion services, Docker Compose can describe a group of containers for local/test environments. Example:

```yaml
services:
  app:
    image: example/my-app:1.0.0
    ports:
      - "8080:8080"
    environment:
      APP_ENV: local
      DB_HOST: db
    depends_on:
      - db

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-only-password
```

This example is for local environments only. Never use sample passwords or this configuration as production secrets. `depends_on` mainly controls container startup order in Compose; it does not guarantee the database is ready for connections without an appropriate health check and condition.

For production, orchestrators like Kubernetes or managed container platforms handle replicas, scheduling, service discovery, rolling updates, health checks, and restart policies.

## 13. Conceptual Deployment on Kubernetes

In Kubernetes, a `Deployment` declares the desired state of a set of Pods running an image. Controllers strive to maintain replica counts and roll out Pod updates per configured strategy.

Illustrative manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  replicas: 2
  selector:
    matchLabels:
      app: my-app
  template:
    metadata:
      labels:
        app: my-app
    spec:
      containers:
        - name: app
          image: registry.example.com/team/my-app:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: APP_ENV
              value: production
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
```

In this example:

- `replicas: 2` requests maintaining two Pods.
- `image` specifies the container image to run.
- `containerPort` documents the port the container is expected to listen on; it does not create a Service or expose an Internet port on its own.
- `env` supplies runtime configuration.
- `resources` declares CPU/memory requests and limits.

To reach the application from other Pods or outside the cluster, a `Service` and usually an `Ingress`/`Gateway` or load balancer are required. Exposing ports and routing traffic are part of deployment configuration.

### Health Checks: Liveness and Readiness

Kubernetes defines probe types for distinct purposes:

- **Liveness probe:** checks whether the container is still alive according to application criteria. On repeated failures per config, kubelet may restart the container.
- **Readiness probe:** checks whether the application is ready to accept traffic. While unready, the Pod is removed from the Service's serving endpoints.
- **Startup probe:** for slow-starting apps, postponing liveness/readiness evaluation until startup completes.

Example if the application exposes health endpoints:

```yaml
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            initialDelaySeconds: 15
            periodSeconds: 20
```

These paths are only examples; the application must actually serve matching endpoints. Do not tie both readiness and liveness to a database dependency check in a way that causes a database outage to restart all instances repeatedly. Liveness should answer whether the process is alive and can recover; readiness should answer whether the instance should receive traffic right now.

### Secrets and ConfigMaps

Kubernetes provides `ConfigMap` for non-sensitive configuration and `Secret` for sensitive data. Configure RBAC, encryption at rest, and proper secret management workflows; never assume a default `Secret` object is fully protected just because its values are encoded.

## 14. Rolling Updates, Rollbacks, and Releases

When releasing a new version, the deployment system replaces old instances in a way that minimizes disruption. Common strategies:

- **Rolling update:** replaces instances in batches, keeping some older instances serving during rollout.
- **Blue/green:** maintains two environments, shifting traffic from the old environment to the new one once readiness is verified.
- **Canary:** sends a small share of traffic or users to the new version, monitoring metrics before scaling out.

The choice depends on architecture, platform, database compatibility, and acceptable risk.

### Rollback Is Not Just Reverting to an Old Image

If a new application release changes database schemas, message formats, or stored data, reverting to an old image may not be enough. Design migrations to remain backward-compatible during the transition window, and prepare backup and data rollback plans if needed.

A safe release should record:

- Deployed image digest.
- Source commit and artifact version.
- Corresponding deployment configuration.
- Database migrations executed.
- Test and approval results.
- Metrics/logs during and after rollout.

When an incident occurs, the team needs to know exactly which image is running and how to revert to a known-good version.

## 15. CI/CD Pipeline from Source Code to Production

A pipeline typically separates clear stages:

```text
Commit / Pull Request
        |
        v
Compile + Unit Test + Quality checks
        |
        v
Package JAR/WAR
        |
        v
Publish artifact / save checksums
        |
        v
Build container image
        |
        v
Scan image + dependencies + provenance
        |
        v
Push image to registry
        |
        v
Deploy staging
        |
        v
Smoke / Integration / Acceptance tests
        |
        v
Approval or policy gate
        |
        v
Deploy production
        |
        v
Monitor + rollback if needed
```

Not every project needs every stage inside one pipeline. Still, distinguish building, packaging, image creation, and deployment so you know which stage produced a failure or requires approval.

### Artifacts and Images Must Be Traceable

An image should link back to:

- The packaged Java artifact.
- The application version.
- The source commit.
- JDK/build tool/plugin versions.
- Dependency graph or lock state.
- Base image and base image digest.
- Test and security scan results.

When the exact same image moves from staging to production, you reduce the risk of two environments running two different builds. Environment differences are supplied at deploy time, while the image is pinned by digest.

### Never Rebuild Arbitrarily per Environment

If a pipeline rebuilds from source separately for staging and production, the two images can diverge due to dynamic dependencies, changed base images, timestamps, or build flags. A reliable pattern builds and verifies one image, then promotes that exact image across environments using the same digest with environment-specific config.

## 16. Distinguishing Errors in Packaging, Image Build, and Deployment

When an application fails to run, identifying the failing stage prevents fixing the wrong layer.

| Symptom | Stage to Investigate | Example Causes |
|---|---|---|
| `javac` fails to compile | Build/packaging | Source error, compile dependency, wrong JDK. |
| Fails to create JAR/WAR | Packaging | Wrong task/goal, archive config, or plugin error. |
| JAR runs locally yet container reports missing class | Image/runtime packaging | Missing runtime dependency or wrong classpath. |
| Container exits immediately after start | Image entrypoint/runtime | Wrong `Main-Class`, command, Java version, or missing required config. |
| Container runs yet is unreachable | Deployment/network | Port mapping, Service, ingress, bind address, or firewall. |
| App fails to connect to database | Deployment/configuration | DNS, credentials, network policy, TLS, or database not ready. |
| Pod restarts continuously | Runtime/health/resources | Crash, OOM, overly aggressive liveness probe, or slow startup. |
| Works in staging yet fails in production | Environment/configuration | Different secrets, endpoints, permissions, resource limits, or data. |
| Image rolled back yet errors persist | Data/protocol compatibility | Schema or message format changed incompatibly. |

### Basic Investigation Commands

Inspect local images:

```shell
docker images
```

Inspect containers:

```shell
docker ps -a
```

Inspect logs:

```shell
docker logs my-app
```

Inspect container configuration and state:

```shell
docker inspect my-app
```

With Kubernetes, common commands:

```shell
kubectl get pods
kubectl describe pod <pod-name>
kubectl logs <pod-name>
kubectl get deployment my-app
kubectl rollout status deployment/my-app
```

Logs show what the application prints; `describe` and events uncover scheduling, image pull, probe, or resource errors. Confirm the right namespace and container if a Pod runs multiple containers.

## 17. Resource Management and JVM Behavior in Containers

Containers can have CPU and memory limits. The JVM needs to respect those limits when sizing heap and thread pools. Modern JDKs support container awareness in many environments, though you must verify the JDK version and JVM flags used.

### Memory Limit Is Not Heap Limit

If a container has a 512 MiB memory limit, do not set `-Xmx512m` and expect things to stay safe. The JVM also needs native memory, metaspace, thread stacks, code cache, direct buffers, and other regions. Heap must stay below the total limit to leave room for those areas and operational headroom.

You can configure heap via `-Xmx` or appropriate memory percentage flags, grounded in measurements and realistic load. Monitor RSS/container memory, GC, heap usage, and OOM events.

### CPU Limits and Thread Pools

CPU quotas can affect how many processors the JVM sees and how frameworks size thread pools. If an app spawns too many threads or sizes pools from host CPU count instead of container quota, performance can degrade or context switching can spike. Check CPU limits, JDK version, and executor/pool configuration.

### Shutdown Grace Period

Platforms typically send `SIGTERM` first and wait a grace period before force-killing if the container has not exited. Applications need shutdown hooks or lifecycle handlers to close servers, flush logs, and finish in-flight work. The grace period must be long enough, yet bounded so rollouts do not hang.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Creating a JAR creates a container image | A JAR is a Java artifact; an image also holds a runtime/filesystem and metadata. |
| `EXPOSE 8080` opens the port to the host | It is descriptive port metadata; you still need port publishing/mapping or Service/Ingress. |
| A container is a VM with its own kernel | Containers share the host kernel and isolate processes/resources at OS level. |
| Images and containers are the same thing | An image is a template; a container is an instance created from that image. |
| Images always contain the database and app data | Databases are usually separate services; persistent data needs dedicated storage. |
| Having `Main-Class` guarantees the JAR runs | Still requires runtime dependencies, matching Java version, and config. |
| A Dockerfile only ever needs to copy a JAR | Needs the right runtime, dependencies, command, user, ports, and extra files. |
| Env vars are safe for storing all secrets | Env vars can leak via process metadata/logs; use an appropriate secret mechanism. |
| Image tags are immutable | Tags can be reassigned; digests identify exact image contents. |
| Deployment is just running `docker run` | Production also requires config, networking, health checks, replicas, resources, rollouts, and monitoring. |
| Rolling back an image always restores the system | Database or data changes may be incompatible with the older image. |
| Staging and production must build two separate images | Usually promote the exact verified image and pass environment-specific config. |

## 19. Practical Workflow from Java to Container

For a small Java application, you can practice in this order:

1. Create an application with a main class and an observable endpoint or feature.
2. Use Gradle or Maven to compile, run tests, and package a JAR/WAR.
3. Inspect the artifact, manifest, version, and runtime dependencies.
4. Write a Dockerfile using a suitable Java base image.
5. Create a `.dockerignore` based on how the Dockerfile receives the artifact or source.
6. Build an image with a versioned tag.
7. Run the container locally, map ports, and pass configuration via environment variables.
8. Inspect logs and confirm the container actually serves requests.
9. Test running as a non-root user with appropriate resource limits.
10. Push the image to a test registry, recording tag and digest.
11. Deploy to staging with dedicated configuration, secrets, and health checks.
12. Run smoke/integration tests, watching logs and metrics.
13. Try rolling out a new version and verify how to roll back to the previous digest.

In real environments, add approvals, security scanning, secret management, data backups, and observability per organizational policy.

## 20. Scenario Exercises

**Scenario 1: The JAR runs on a developer's machine, yet the container reports a missing class.**

Check whether the JAR is a Thin JAR, which dependencies sit in `runtimeClasspath`, whether the Dockerfile copies `lib/`, and whether `ENTRYPOINT` configures the classpath accurately.

**Scenario 2: The image builds cleanly, yet the container exits immediately.**

Read `docker logs` and inspect the command/entrypoint, Java version, manifest, required environment variables, and exit code. Image build success only proves the image was built, not that the application starts cleanly.

**Scenario 3: The container is running, yet users cannot reach it.**

Check whether the application binds to `0.0.0.0`, container ports, `-p` or Kubernetes Service, ingress/load balancer, and firewall/network policies.

**Scenario 4: The Pod restarts repeatedly after adding a liveness probe.**

Check the probe endpoint, startup duration, timeout, failure threshold, and logs. An overly aggressive probe can restart an application while it is still starting up or briefly overloaded.

**Scenario 5: Rolling back the image leaves the application failing when accessing the database.**

Check schema migrations, modified data, query compatibility, and compatibility of the older app version with the current schema. Rollbacks must account for data state, not just images.

After completing these exercises, you should be able to distinguish Java artifacts, container images, and deployments; know what inputs each step takes and what outputs it produces; explain where the runtime, configuration, and secrets are supplied; and trace errors to the exact stage where they belong. This forms the foundation for packaging and deploying Java applications consistently from development machines to operational environments.
