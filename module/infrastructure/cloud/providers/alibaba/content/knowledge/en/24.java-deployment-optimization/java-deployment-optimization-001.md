# Choosing a JDK and Building Production Java Images on Alibaba Cloud

## 1. Problem Statement and Learning Outcomes

In the `CLOUD_PROVIDERS_ALIBABA` module, Java applications can run on ECS, be deployed as containers in Alibaba Cloud Container Service for Kubernetes (ACK), or participate in microservices architectures connecting VPC, databases, and event services. Regardless of the chosen runtime model, the Java runtime and deployment image must be **stable, reproducible, easy to patch for security, appropriately sized for resources, and observable**.

After this lesson, learners can:

1. Choose a JDK version, OpenJDK distribution, CPU architecture, and base operating system according to production requirements.
2. Distinguish between the JDK at the build stage and the Java runtime at runtime; build a multi-stage Docker image for a Spring Boot application.
3. Verify the image for functionality, execution permissions, memory limits, and version provenance before pushing it to Alibaba Cloud Container Registry (ACR).
4. Use the same verified image to deploy to ACK, configure health probes, resource requests/limits, and minimal security settings.
5. Determine when to optimize image size, startup time, memory, and cost without degrading maintainability.

**Running scenario:** the team is building the `java-api` REST API with Spring Boot, using Java 21 and Maven, running on ACK, storing images in ACR, accessing the database over VPC, writing logs to standard output, and exposing health endpoints via Spring Boot Actuator. The registry names, namespaces, image digests, and resource capacities below are **illustrative values** and must be replaced with actual configurations.

```mermaid
flowchart LR
    A["Java source code + tests"] --> B["Build with pinned JDK"]
    B --> C["OCI image: Java runtime + app"]
    C --> D["Scan, sign, and store in ACR"]
    D --> E["ACK: run by digest"]
    E --> F["VPC, DB, and Alibaba Cloud services"]
    E --> G["Health, logs, metrics, traces"]
```

## 2. Choosing a Java Version and JDK Distribution

### 2.1. Choose by Support Lifecycle, Not Just the Latest Version

As of 2026, Java **17, 21, and 25** belong to Long-Term Support (LTS) releases. Non-LTS releases have shorter upgrade cycles. LTS does not mean every vendor provides indefinite support: **patch schedules, terms of use, and support end dates depend on the vendor**.

| Option | Suitable When | What to Verify |
| --- | --- | --- |
| Java 17 LTS | Applications or libraries are already stable on 17; gradual migration is needed | Security patch window and upgrade plan to 21/25 |
| Java 21 LTS | Platforms, libraries, and frameworks already support it well; balancing adoption with features | Compatibility of drivers, agents, build tools, images, and update policies |
| Java 25 LTS | New projects or an ecosystem with verified compatibility; wanting the latest LTS lifecycle | Actual support from frameworks, native libraries, agents, and vendors |

**Selection rule:** determine the minimum Java version supported by the framework; test on the target LTS version; then pin the version for both build and runtime. The example in this lesson uses **Java 21** for illustration, which does not imply Java 21 is mandatory for every application.

A JDK version change can affect bytecode, TLS, CA certificates, garbage collection behavior, JNI libraries, and Java agents. Running successfully on a developer machine is not enough to conclude the image will run well on ACK.

### 2.2. Choosing a Distribution and Base Image

You may consider Eclipse Temurin, Amazon Corretto, Azul Zulu, Alibaba Dragonwell, or Oracle JDK depending on organizational policy. Evaluate using the same criteria:

- **Patches and support:** release channels, CVE update schedules, SLAs, and licensing terms of each distribution.
- **Architecture:** whether the image has manifests for `linux/amd64` or `linux/arm64`, matching the planned ECS/ACK node types.
- **Base OS:** Debian/Ubuntu or UBI are generally convenient for JNI/native dependencies using `glibc`; Alpine uses `musl` and therefore requires compatibility verification before selection.
- **Certificates and internationalization:** CA bundle, timezone data, and fonts/locales if the application generates PDFs or processes languages.
- **Operations:** ability to generate thread dumps, Java Flight Recorder (JFR), heap dumps, and integrate OpenTelemetry/monitoring agents.

Read the **image tag and contents carefully**; do not assume the `latest` tag remains fixed. For example, `eclipse-temurin:21-jdk-jammy` is a build environment containing a JDK; `eclipse-temurin:21-jre-jammy` is a typically lighter runtime. Use a JRE only when the application and agents do **not** require compiler tools or JDK modules missing at runtime.

**Legal note:** if choosing Oracle JDK, verify the license terms for the **exact update version and intended use**. Licensing policies can change between LTS lines; do not assume every Oracle JDK release is free under the same conditions.

### 2.3. Pinning the Build/Runtime Contract

Record four pieces of information in the build configuration or release documentation: target Java version, distribution, image operating system, and CPU architecture. With Maven, for example:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
<build>
    <finalName>app</finalName>
</build>
```

`maven.compiler.release` instructs the compiler to emit API/bytecode compatible with Java 21. At runtime, **the runtime must support the compiled bytecode**; setting Java 21 for both build and runtime helps reduce unintended differences. Use Maven Wrapper (`mvnw`, `.mvn/` directory) or Gradle Wrapper to pin the build tool; manage dependencies using appropriate versions and locks/BOMs.

## 3. Designing Production Images

A production image should have the following characteristics:

| Requirement | How to Meet It | Reason |
| --- | --- | --- |
| Reproducible builds | Pin Java, dependencies, builder, and base image by digest in the release pipeline | Reduces variance between builds |
| Lean runtime image | Multi-stage build: copy only the JAR and required runtime components | Excludes compiler, caches, and source code from the final image |
| Least privilege | Run with a non-root UID/GID | Limits impact if the application is exploited |
| Config separated from image | Receive config via environment variables, Secrets/configs provided by the platform | Uses the same artifact across environments |
| Observable | Log to stdout/stderr, health endpoints, metrics/tracing | Easy to monitor on ACK and CloudMonitor |
| Traceable deployments | Tag by commit/version and deploy by digest | Prevents content behind the same tag from changing |

Do not trade compatibility for the smallest image. Distroless and `jlink`-built runtimes can reduce size, but they lack diagnostic tools and Java modules if misconfigured; they require dedicated testing. An image with a patched, operable runtime is usually better than an ultra-small image that is hard to troubleshoot.

## 4. Practicing a Multi-Stage Dockerfile

Assume a Spring Boot Maven project has `pom.xml`, `mvnw`, `.mvn/`, `src/`, configures `<finalName>app</finalName>`, and packages an executable JAR. Before packaging the image in CI, run meaningful tests (unit/integration tests) using the same JDK line. The `-DskipTests` flag below only skips **re-running tests** during the image packaging step; it does not replace the pipeline's test stage.

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
# Stage 1: build with JDK
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

# Install dependencies first; leverage Docker layer cache when source code changes
COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw && ./mvnw -B -ntp dependency:go-offline

COPY src/ src/
RUN ./mvnw -B -ntp -DskipTests package

# Stage 2: runtime without Maven, compiler, and source code
FROM eclipse-temurin:21-jre-jammy
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /app --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=build --chown=10001:10001 /workspace/target/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0 -XX:+ExitOnOutOfMemoryError -Dfile.encoding=UTF-8"
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Explanation of the decisions:

1. **The build stage** uses the JDK and Maven Wrapper, while **the runtime stage** contains only the Java runtime and `app.jar`.
2. Copying `pom.xml` and the Maven Wrapper before `src/` allows the dependency cache to be reused; caching does not replace patch verification.
3. `COPY --chown` and `USER 10001:10001` ensure the container does not run as root. The UID/GID should align with `securityContext` in ACK.
4. The JSON-form `ENTRYPOINT` makes Java the main process so it receives signals from the container runtime; avoid placing the Java process behind a shell that does not forward signals.
5. `-XX:MaxRAMPercentage=65.0` is only a **starting point that must be measured**: the heap still shares memory with metaspace, thread stacks, direct buffers, native memory, and agents. Do not treat 65% as optimal for every workload.

In production CI, replace the base image tag with an **approved digest** (for example `FROM eclipse-temurin:21-jre-jammy@sha256:<actual-digest>`), and maintain a schedule to update digests for new patches. The sample above keeps readable tags so learners can test immediately; tags may be updated by the vendor over time.

Create `.dockerignore` so unnecessary files or secrets are not sent into the build context:

```dockerignore
.git
.idea
.vscode
target
**/*.log
.env
*.pem
*.key
```

Do not put credentials, private keys, database passwords, or configuration files containing secrets into the image, even in the build stage. If the build needs access to a private Maven repository, provide the secret in CI or via an appropriate BuildKit secret mount mechanism; do not pass secrets through `ARG`/`ENV` as they can leak in metadata or layer history.

### 4.1. Build and Smoke Test on a Development Machine

```bash
# Run tests with the matching JDK 21 before packaging
./mvnw -B -ntp verify

docker build --pull -t java-api:local .
docker image inspect java-api:local

# Simulate resource limits and a read-only filesystem
docker run -d --name java-api-test \
  --memory=1g --cpus=1 \
  --read-only --tmpfs /tmp:rw,size=64m \
  -p 8080:8080 java-api:local

curl -fsS http://localhost:8080/actuator/health/readiness
docker logs java-api-test
docker rm -f java-api-test
```

This smoke test assumes the project includes the Spring Boot Actuator dependency and has health probes enabled (`management.endpoint.health.probes.enabled=true`). For non-Spring Boot applications, replace the URL with the actual health endpoint. Test startup failure cases and inspect logs before cleaning up the container. If the application needs to write temporary files, grant only a specific directory or volume; avoid writing to the root filesystem.

## 5. Pushing Images to Alibaba Cloud Container Registry

ACR stores and distributes container images. With ACR Enterprise Edition, first create the instance, namespace, repository, and access permissions appropriate for the region. A common domain format is `<instance-name>-registry.<region>.cr.aliyuncs.com`; **retrieve the actual endpoint from the ACR console**, as network configuration and editions may differ.

The example below uses a Bash-compatible shell. `ACR_USER` and `ACR_PASSWORD` are supplied by the pipeline's secret manager and are not hardcoded in source files:

```bash
REGISTRY="<instance-name>-registry.<region>.cr.aliyuncs.com"
IMAGE="$REGISTRY/<namespace>/java-api:1.0.0-<git-sha>"

docker tag java-api:local "$IMAGE"
printf '%s' "$ACR_PASSWORD" | docker login "$REGISTRY" \
  --username "$ACR_USER" --password-stdin
docker push "$IMAGE"
docker buildx imagetools inspect "$IMAGE"
```

After pushing, retrieve the **image/manifest digest matching the architecture** and record it alongside the commit, SBOM, scan results, and build date. When deploying, prefer the `repository@sha256:<digest>` format; tags are for human identification of releases. Verify RAM push/pull permissions, ACR-specific credentials, accessibility from VPC/ACK, private endpoint configuration, and network scope. Do not expose ACR to the Internet just as a quick fix for connectivity errors.

If ACK uses multiple node types such as `amd64` and `arm64`, create a **multi-platform image** when all dependencies and native libraries support it:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t "$IMAGE" --push .
docker buildx imagetools inspect "$IMAGE"
```

Multi-architecture builds require a supporting Buildx builder and may need emulation or native builders configured. Always inspect the manifest and run smoke tests on each architecture; Java bytecode is cross-platform, but JNI or Java agents may not be.

## 6. Running the Image on ACK as a Production Workload

A good container image is only half the job. An ACK Deployment also requires resource limits, health probes, execution permissions, and an update strategy. The condensed `Deployment` example below uses the image **by digest**, two replicas, and a dedicated temporary directory:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-api
  labels:
    app: java-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-api
  strategy:
    type: RollingUpdate
  template:
    metadata:
      labels:
        app: java-api
    spec:
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: java-api
          image: <registry>/<namespace>/java-api@sha256:<actual-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

Placeholders in the `image` field must be replaced with a **valid ACR path and actual digest** before `kubectl apply`. For private repositories, configure pull permissions via supported ACK/ACR mechanisms or appropriate `imagePullSecrets`; do not hardcode passwords in manifests.

In `application.properties` of the Spring Boot example:

```properties
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

The application must include `spring-boot-starter-actuator`. Ensure the graceful shutdown duration does not exceed the Pod termination budget and that health endpoints are accessible only within authorized scopes. If the database experiences a transient error, **readiness** can report that the Pod should not receive traffic; **liveness** should reflect process health, avoiding tight coupling to the database that would cause all replicas to restart simultaneously. `startupProbe` provides a window for slow-starting applications.

For ECS without Kubernetes, reuse the same image and similar principles: restrict OS privileges, enforce resource limits, handle SIGTERM, configure load balancer health checks, and monitor logs/metrics. The deployment workflow differs, but **the artifact does not need to be rebuilt per environment**.

## 7. Measured Optimization: Size, Time, and Cost

Before optimizing, establish a baseline for the **same workload**: image size pulled to the node, time from Pod start to readiness, p50/p95 latency, throughput, CPU, RSS/working set, GC pauses, heap usage, OOMKill rate, and restart count. Track ECS/ACK, network, and ACR costs as replica counts or deployment frequency increase.

| Technique | Expected Benefit | Trade-offs / How to Measure |
| --- | --- | --- |
| Multi-stage + JRE runtime | Reduces size compared to images with full Maven/JDK | Measure compressed size, pull speed, and debuggability |
| Spring Boot layered JAR | Allows caching dependencies separately from application code | Verify support in your Spring Boot version and Dockerfile |
| Smaller base image or `jlink` | Can reduce MB and OS/JDK surface | Test CA certs, fonts, timezone, modules, JNI, diagnostics |
| JVM heap sized to container limit | Prevents heap from consuming all Pod RAM | Measure heap, native memory, GC, and OOMKill |
| AOT cache/CDS, class loading tuning | Can reduce startup time | Depends on Java version and framework; benchmarks decide |
| Multiple replicas + autoscaling | Increases load capacity and fault tolerance | Resource requests, HPA, quotas, and resulting cost |

### 7.1. Splitting Spring Boot Layers

Spring Boot supports packaging JARs in layers. For versions with `jarmode=tools` and `spring-boot-jarmode-tools`, you can inspect and extract them:

```bash
java -Djarmode=tools -jar target/app.jar list-layers
java -Djarmode=tools -jar target/app.jar extract --layers --destination extracted
```

Then, in a multi-stage Dockerfile, copy the dependencies, Spring Boot loader, snapshot dependencies, and application directories sequentially into separate layers following the guide for your **exact Spring Boot version**. The main benefit is layer caching and pulling; splitting layers **does not automatically** reduce heap usage or latency. On older Spring Boot versions, `jarmode` syntax and extraction mechanisms may differ.

### 7.2. Buildpacks and Jib

If you prefer not to maintain a Dockerfile manually, consider:

- **Cloud Native Buildpacks:** `./mvnw spring-boot:build-image` (with the corresponding Spring Boot plugin) to build an image via buildpacks, including runtime selection. Check builder/run images, architecture support, and base update capabilities.
- **Jib:** a Maven/Gradle plugin that builds layered images without writing a Dockerfile, convenient in pipelines, though you must still manage base images, credentials, and scanning.

Do not switch tools merely for a prettier size number. Choose based on required control, auditability, build time, cold start, security policies, and the team's operational capability.

### 7.3. Memory and JVM Behavior in Containers

If a Pod has a 1 GiB limit, setting heap to 65% only gives the JVM around 0.65 GiB; it does **not** cap total process memory at that level. There are also metaspace, thread stacks, direct buffers, code cache, TLS/JNI, and Java agents. Therefore:

1. Set requests/limits based on measured load profiles; do not set requests too low to avoid node oversubscription during scheduling.
2. Compare `MaxRAMPercentage` against fixed `-Xmx` settings when a workload has strict memory requirements; avoid setting conflicting flags simultaneously.
3. Monitor heap and **RSS/native memory** together; `OOMKilled` can occur even when the heap is not full.
4. Track GC, latency, and startup under the exact CPU/memory settings of ECS/ACK; low CPU quotas can prolong startup.

## 8. Supply Chain and Operational Security

A production image passes through multiple systems: source code, CI, registry, ACK nodes, and dependent services. A verifiable checklist:

1. **Provenance:** commit, JDK/base versions, Maven dependencies, and image digest are recorded with the release; tags follow clear conventions.
2. **Scanning and updates:** generate an SBOM, scan OS/JDK/dependencies for CVEs, triage risk severity, and rebuild when base images receive patches; prioritize traceability to fixes.
3. **Least privilege:** image runs under a non-root UID; ACK uses `allowPrivilegeEscalation: false` and a read-only filesystem where the app supports it; RAM roles have only necessary permissions.
4. **Secret management:** use Secret/KMS mechanisms and appropriate workload identities; never put AccessKeys in `application.properties`, source code, Docker build args, or logs.
5. **Signing and deployment:** consider image signing/attestation, verify signatures at admission or in the pipeline; pin the deployed digest.
6. **Network and data:** connect ACR/ACK/ECS and databases via VPC/private endpoints when appropriate; use TLS for connections requiring protection; restrict Security Groups/NetworkPolicies.
7. **Observability and recovery:** structured logs to stdout, metrics/traces tagged with release labels, alerts for OOM/restarts/5xx, and a mechanism to roll back to a known-good digest.

In Alibaba Cloud, ACR stores images; ACK runs workloads; RAM/VPC control identity and networking; CloudMonitor and corresponding log services support monitoring. Configure permissions, regions, and budgets per environment rather than copying learning examples verbatim.

## 9. Common Errors and Isolation

| Symptom | Common Cause | Check / Fix |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Build Java is newer than runtime Java | Check `java -version` in build/runtime; verify `maven.compiler.release` |
| `exec format error` on startup | Incompatible CPU architecture/platform | Check `docker buildx imagetools inspect` and node architecture |
| `ImagePullBackOff` on ACK | Wrong repository/digest, missing permissions, or unreachable ACR | Check Pod events, registry endpoint, credentials, and networking |
| `CrashLoopBackOff` | Startup error, missing config/Secret, or overly aggressive probes | `kubectl logs`, `kubectl describe pod`, startup probe |
| `OOMKilled` even though heap is not full | Total RAM (heap + native + agents) exceeds limit | Compare memory limit, RSS, GC, direct memory, thread count |
| `Permission denied` writing files | Non-root user or read-only filesystem | Move temporary writes to `/tmp`/volumes, set proper ownership |
| TLS/driver/native library errors | Incompatible CA, JDK distro, `glibc`/`musl`, or architecture | Compare runtime base, certificate store, JNI dependencies |
| Image size remains large | Copying entire build context, extra artifacts, or JDK in final image | Inspect `docker history`, multi-stage build, and `.dockerignore` |
| `docker login` succeeds but push is denied | Wrong RAM/repository permissions or wrong credentials | Verify ACR policies, namespace, repository, and push permissions |

When troubleshooting, prioritize data from the **exact running digest**: image ID, Java version, Pod events, logs, metrics, resource limits, and release metadata. Never apply quick fixes in production via `docker exec` and treat them as permanent patches; changes must go back through source/build to remain reproducible.

## 10. Hands-on Exercise and Acceptance Criteria

**Requirement:** build a REST API with `GET /hello` and Actuator health, run it on a machine with Docker, then push the image to ACR and test deploying it to a dedicated ACK namespace. If you do not yet have an Alibaba Cloud account, complete the local steps and prepare the manifests/environment variables for later deployment.

1. Configure Maven to produce a Java 21 JAR named `app.jar`, and run `./mvnw verify` successfully.
2. Build a two-stage Dockerfile; record the image digest, size, and `java -version` of the base runtime. Verify the image contains no source code, Maven, or secrets.
3. Run the container with UID 10001, read-only filesystem, mounted `/tmp`, `--memory=1g`; verify `/hello` and readiness succeed.
4. Push a commit-tagged image to ACR; record the returned digest. Deploy to ACK using that exact digest, with at least two replicas and probes configured.
5. Create a misconfiguration scenario to prove readiness stops receiving traffic; restore the configuration and observe the Pod return to Ready.
6. Measure cold start, RSS, latency, and restart count. Try adding a layered JAR or smaller base image, and compare results before deciding on changes.

**Acceptance criteria** are met when you can trace the exact same image digest from registry to Pod; the container does not run as root; the API and health endpoints work; the Pod becomes ready after startup; the application handles SIGTERM and stops cleanly; and logs/metrics are sufficient to diagnose failures. Actual measurements and limits must be recorded, not inferred from illustrative examples.

## References

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — support lifecycle and licensing terms by version.
- [Eclipse Temurin Docker Official Image](https://hub.docker.com/_/eclipse-temurin) — list of tags, distributions, and supported architectures.
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — separating build/runtime and reducing final image contents.
- [Spring Boot: Dockerfiles](https://docs.spring.io/spring-boot/reference/packaging/container-images/dockerfiles.html) — layered JARs and `jarmode=tools`.
- [Alibaba Cloud: Push and pull images using ACR Enterprise Edition](https://www.alibabacloud.com/help/en/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images) — login, tagging, and push/pull workflow.
- [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/) — behavior of the three health probe types.
