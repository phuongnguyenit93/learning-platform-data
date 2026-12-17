# Packaging the Application, Runtime Image, and Deployment Configuration Separately

## 1. Three Components to Keep Separate

A Java application can be deployed consistently across development, staging, and production when separating three components:

1. **Application artifact:** the built application code, such as a JAR/WAR and packaged or co-distributed dependencies.
2. **Runtime image:** the execution environment consisting of the JVM, required JDK modules, OS libraries, and filesystem layout needed by the process.
3. **Deployment configuration:** environment-dependent values such as endpoints, feature flags, connection limits, JVM options, resource limits, secrets, and probes.

The three components have different lifecycles. The application artifact changes when releasing an application version. The runtime image changes when upgrading the JDK, OS base, or native libraries. Deployment configuration changes when environments, infrastructure, or operational policies change.

If you mix them into a single image, every endpoint or secret change may force an image rebuild; if you build separate artifacts per environment, proving staging ran the exact same binary becomes harder. Separation lets you build once, test that artifact, and promote the same artifact across environments with corresponding configurations.

The goal is clarity on which application is running, which runtime executes it, and which configuration governs that instance.

## 2. Deployment Model

~~~mermaid
flowchart TD
    A[Source code and dependencies] --> B[Build pipeline]
    B --> C[Application artifact]
    R[JDK and OS base] --> S[Runtime image]
    C --> I[Container image]
    S --> I
    I --> D[Registry: immutable image digest]
    D --> E[Deployment manifest]
    F[Environment config] --> E
    G[Secrets manager] --> E
    E --> H[Container process]
    H --> J[JVM + application]
~~~

The diagram illustrates a common flow: the build produces the application artifact; the runtime image provides the JVM; the two combine into a container image; the deployment manifest references the image digest and injects environment configuration when creating containers.

Some systems package JARs inside the runtime image; others distribute the artifact and runtime image separately and combine them at deployment time. Either way, clearly track the version and provenance of each component.

## 3. Application Artifact

The application artifact is the versioned output of the build process. For Java, it is typically:

- An executable JAR containing the application and dependencies.
- An application JAR alongside a separate dependency directory.
- A WAR deployed into a servlet container.
- Multiple modules/JARs running on the module path.

The artifact should be produced from a defined source revision and dependency lock/versions. One artifact can be tested across multiple environments without altering bytecode just to change endpoints or secrets.

### 3.1. Dependencies and Reproducible Builds

The build should lock:

- JDK/compiler version.
- Plugin and build tool versions.
- Dependency versions.
- Dependency source repositories.
- Build flags and profiles affecting bytecode.
- Source revision and code generation steps.

Maven/Gradle locks or dependency verification reduce the risk of identical source pulling different dependencies across two builds. In Maven, use dependency management and pinned plugin versions; in Gradle, enable dependency locking and verification.

Do not let production builds rely on dynamic versions like `1.+`, `LATEST`, or uncontrolled snapshot artifacts.

### 3.2. Do Not Embed Environment Configuration into the Artifact

Values like database hostnames, service URLs, tenant identifiers, feature flags, and secrets typically vary across environments. Do not compile these values into source or default resources if they must change at deployment.

For example, the artifact may contain the property name `database.url`, while the actual value is supplied when the container runs.

Some information may be build-time configuration if it genuinely alters the artifact, such as protocol generation or compile-time features. Distinguish it clearly from deployment configuration and record it in provenance.

### 3.3. Inspecting Artifacts

~~~bash
jar tf app.jar
sha256sum app.jar
~~~

On Windows you can use `Get-FileHash app.jar -Algorithm SHA256`. Hashes identify artifact contents, though they must be stored with build metadata to trace which source revision and pipeline run produced the hash.

Verify:

- Main class/manifest or module entry point.
- All required dependencies are present with correct versions.
- Required resources are inside the artifact.
- No secrets or production config files were packaged accidentally.
- Licenses/SBOM and security scans have been handled per pipeline policy.

## 4. Runtime Image

The runtime image provides the environment the JVM and application need to run:

- JVM executable and runtime libraries.
- Required JDK modules.
- Native libraries and compatible OS libraries.
- CA certificates and timezone/locale data if needed.
- Working directory, user/group, and filesystem layout.

The runtime image can be a full JDK, a custom runtime image built with `jlink`, or a standardized container base. Choose based on diagnostics needs, module compatibility, native dependencies, and footprint.

### 4.1. Separating Runtime Builds from Application Builds

The runtime image should carry an explicit version, specifying JDK vendor, update, OS base, and architecture. When applying a JDK security update, you can rebuild the runtime image and repackage it with the validated compatible application artifact.

Do not treat `latest` as a reproducible version. Readable tags are helpful, yet production deployments should pin image digests so the exact running bytes are known.

### 4.2. Full JDK or jlink Runtime?

A full JDK simplifies diagnostics and provides all standard modules. A `jlink` runtime image is smaller when keeping only required modules, yet reflection, `ServiceLoader`, TLS providers, locales, JMX/JFR, and native integration must be verified.

If a minimal runtime image lacks `jcmd` or `jfr`, establish a compatible diagnostics plan. Never strip tools solely to reduce image size and thereby lose incident investigation capability.

## 5. Container Image Combining Artifact and Runtime

A multi-stage Dockerfile can compile the application in an initial stage and copy only the artifact into the runtime stage:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./mvnw -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This example only illustrates structure. Confirm that the base image tags actually exist, JDK/JRE are compatible, dependencies are packaged properly, and the final image contains OS libraries required by the app.

### 5.1. Build Once, Promote Many

A pipeline can:

1. Build the artifact from a source revision.
2. Run unit/integration tests.
3. Package the container image.
4. Scan the image and generate SBOM/provenance.
5. Push the image with a version tag and capture its digest.
6. Deploy that exact digest to staging.
7. Run smoke, integration, and performance checks.
8. Promote that exact digest to production with production deployment configuration.

Do not rebuild the image just to change a production URL or secret. If code or dependencies must change, produce a new artifact/image version and re-run verification steps.

### 5.2. Tags and Digests

A tag such as `orders-api:2.4.1` helps humans identify a release. Tags can be overwritten depending on registry policy. A digest such as `sha256:...` identifies immutable image content.

Deployments should reference digests or ensure the registry enforces immutable tags. On rollback, you can revert to the prior digest alongside its compatible configuration.

## 6. Deployment Configuration

Deployment configuration consists of values supplied at runtime. Examples:

| Category | Examples | Appropriate management place |
|---|---|---|
| Application settings | Feature flags, timeouts, batch sizes | ConfigMap/config service |
| Connection endpoints | DB host, broker URL, API base URL | ConfigMap or service discovery |
| Credentials | Passwords, API tokens, private keys | Secret manager/Kubernetes Secret |
| JVM options | Heap percentage, GC logging, JFR options | Container args/env or deployment template |
| Resource limits | CPU, memory, ephemeral storage | Deployment manifest/orchestrator |
| Probes | Startup/readiness/liveness paths and timing | Deployment manifest |
| Scaling | Replica count, autoscaling thresholds | Deployment/HPA configuration |

Configuration must have schemas, data types, safe defaults, and startup validation. Never silently fall back from an invalid value to a default that causes an app to connect to the wrong environment.

### 6.1. Environment Variables

Environment variables are a common way to pass configuration into containers:

~~~bash
APP_ENV=production
DATABASE_URL=jdbc:postgresql://db.internal:5432/orders
HTTP_PORT=8080
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65"
~~~

The application can read them via:

~~~java
String environment = System.getenv("APP_ENV");
String databaseUrl = System.getenv("DATABASE_URL");
String port = System.getenv().getOrDefault("HTTP_PORT", "8080");
~~~

Environment variables suit small, simple values. For large configurations, complex structures, or secrets needing file permissions/rotation, mounted files or a secret manager client may fit better.

Environment variables are captured at process creation time. Updating a ConfigMap/Secret mapped as env vars usually requires recreating containers/pods for the process to pick up new values.

### 6.2. File Configuration

Applications can read configuration from mounted files:

~~~bash
java -Dapp.config=/etc/orders/application.yaml -jar app.jar
~~~

The file path is part of the deployment contract. Ensure:

- The file exists before the JVM starts.
- The process user has read permission.
- Configuration conforms to the format/schema.
- The file is not unintentionally overridden by default resources inside the JAR.
- Secret files have appropriate permissions.

Never bake secrets into image layers or commit production configuration files into the repository.

## 7. Configuration Precedence Order

Applications often receive configuration from multiple sources: defaults inside the artifact, mounted files, environment variables, command-line arguments, and configuration services.

An illustrative precedence order:

1. Non-sensitive defaults packaged with the application.
2. Environment-specific configuration files.
3. Environment variables.
4. Command-line overrides.
5. Configuration service under explicit policy.

This is not a mandatory Java order. Frameworks have their own precedence; for instance, Spring Boot defines specific property source rules. Document your application's actual order and avoid having two sources control the same key without clarity on which wins.

### 7.1. Validate Before Readiness

At startup, the application should:

- Parse configuration.
- Check required fields.
- Validate ranges and data types.
- Verify required files/secrets are readable.
- Validate endpoint formats and protocols.
- Never print secrets into logs upon errors.

If configuration is invalid, fail fast with a message identifying the property name and non-sensitive reason. Never include password/token values in exception messages.

## 8. Secret Management

Secrets include database passwords, API tokens, private keys, signing keys, and other credentials. They require separate lifecycles and access controls.

### 8.1. Never Put Secrets into Images

Do not:

- Commit secrets to Git.
- Place secrets in Dockerfile `ENV` or `ARG`.
- Copy production `.env` files into images.
- Pass secrets in build logs or command lines that may be recorded.
- Print secrets in application startup logs.

Docker build secret mounts can supply temporary credentials for build steps accessing private repositories. Those secrets must never be copied into the final image or persisted in layers.

### 8.2. Kubernetes Secrets

Kubernetes Secrets supply sensitive data to pods via env vars or volume mounts. Base64 in manifests is merely encoding, not encryption.

Illustrative example:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
type: Opaque
stringData:
  username: orders_app
  password: replace-through-secret-management
~~~

In real environments, manage values via a secret manager or secure deployment pipeline. Configure encryption at rest for the datastore, least-privilege RBAC, auditing, and rotation. Never put real passwords into committed manifest files.

A pod can mount a secret as a file:

~~~yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
containers:
  - name: orders
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/orders-db
        readOnly: true
~~~

The YAML snippet illustrates part of a Pod/Deployment spec; place it at the proper nesting level when integrating.

### 8.3. Rotation

Secret rotation requires coordination between the provider and the application:

- A new secret is issued.
- The application or connection pool is updated.
- Old connections are replaced per policy.
- Old credentials are revoked after verification.

If secrets are read only once at startup, updating a file does not automatically make the application adopt new credentials. A restart/rollout or a safe reload mechanism is required.

## 9. JVM Options Are Deployment Configuration

JVM options often vary by environment and resource limits. Avoid hard-coding all flags inside the artifact.

Example:

~~~bash
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65 -Xlog:gc*:file=/var/log/orders/gc.log:time,uptime,level,tags"
~~~

Common configuration categories:

- Heap sizing: `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage`.
- GC: collector and logging flags.
- JFR: startup or runtime recording.
- System properties: `-Dapp.config=...`.
- TLS/truststore: store path and type; secret material must be protected.
- Thread/processor tuning: only after measuring workload and container quotas.

`JAVA_TOOL_OPTIONS` is read automatically by the JVM in many launcher scenarios. Some wrappers or platforms have other mechanisms such as `JDK_JAVA_OPTIONS`; check your exact JDK and launcher to avoid duplicating or dropping flags.

Do not apply the same heap percentage across containers with differing memory limits without verifying headroom. Total process memory also includes Metaspace, thread stacks, direct buffers, code cache, and native libraries.

## 10. Kubernetes: Separating Images from Environment Configuration

A Deployment references an image and supplies ConfigMaps/Secrets when creating Pods:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders-api@sha256:replace-with-image-digest
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-api-config-v3
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
~~~

The digest and ConfigMap name in the example are placeholders. In real deployments, the pipeline substitutes the built digest and the generated/verified versioned config name. Requests/limits must be based on application measurements.

### 10.1. ConfigMap

ConfigMaps hold non-sensitive configuration:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v3
data:
  APP_ENV: production
  HTTP_PORT: "8080"
  DATABASE_URL: jdbc:postgresql://orders-db:5432/orders
  REQUEST_TIMEOUT_MS: "2500"
~~~

Never place passwords, tokens, or private keys in a ConfigMap. ConfigMaps can be consumed via env vars or volumes. Update propagation and when the application sees changes depend on mount method and reload mechanisms.

### 10.2. Config Versioning and Rollout

If modifying a ConfigMap in place with the same name, ensure pods roll out when configuration changes. One approach puts a version/hash in the ConfigMap name or Pod template annotation.

Example strategy:

- Create `orders-api-config-v4`.
- Update the Deployment to reference v4.
- Monitor rollout and readiness.
- Roll back the Deployment to v3 if errors occur.
- Delete old configs once no pods reference them.

Versioning makes configuration easier to audit and roll back. For secrets, apply the secret manager's appropriate versioning/rotation mechanism.

## 11. Probes and Lifecycle Are Deployment Configuration

Readiness/liveness/startup probes are deployment policies, while endpoints are provided by the application.

- **Startup probe:** gives the application enough startup time before liveness/readiness are evaluated per configuration.
- **Readiness probe:** determines whether the instance can accept traffic.
- **Liveness probe:** determines whether the process needs restarting when no longer functioning properly.

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /health/ready
    port: http
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /health/live
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

Do not use a single endpoint for all probes if semantics differ. Liveness should not fail merely because a database is temporarily unreachable if restarting cannot fix that failure; readiness can reflect mandatory dependencies to prevent routing traffic to an instance unable to serve.

### 11.1. Graceful Shutdown

When the orchestrator stops a container, the application must receive the signal, stop accepting new requests, complete or cancel in-flight requests, and close resources within the termination grace period.

Verify:

- Does the Java process receive `SIGTERM` cleanly through the entrypoint?
- Does PID 1 forward signals to the JVM?
- Does the HTTP server stop accepting new requests?
- Do executors/consumers stop with bounded timeouts?
- Are connection pools and telemetry exporters closed?
- Do shutdown hooks avoid hanging indefinitely?

Using exec-form `ENTRYPOINT` in Docker usually makes the JVM the direct signal-receiving process. If using a shell wrapper, the script should `exec` Java instead of keeping the shell as the main process.

## 12. Filesystem, User, and Permissions

The runtime image and deployment config should agree on paths:

| Path | Contents | Desired permissions |
|---|---|---|
| `/app` | Application artifact | Read-only after build |
| `/etc/orders` | Config mount | Read-only |
| `/var/run/secrets` | Secret mount | Read-only, least privilege |
| `/var/log/orders` | Logs if writing files | Write only if truly needed |
| `/tmp` | Temporary files | Writable within limits |
| `/var/lib/orders` | Data persisted across restarts, if any | Persistent volume when needed |

Many containers log to stdout/stderr for runtime collection. If the application writes log files, provide a writable volume with rotation/retention; avoid writing logs to the container's writable layer.

Run as non-root with a read-only root filesystem when supported by the app. Provide dedicated writable mounts for temp, dumps, or required data.

## 13. Observability and Diagnostics

Separating runtime/config does not mean sacrificing observability. Design paths and permissions to collect:

- Application logs and startup markers.
- GC logs.
- Thread dumps during starvation/deadlocks.
- Heap dumps on `OutOfMemoryError`.
- JFR recordings to analyze CPU, allocations, locks, and I/O.
- JVM metrics and process/container memory.

If a minimal runtime image lacks `jcmd`, use a diagnostics image or compatible attach workflow. Check PID namespaces, users, filesystem permissions, and JDK build.

Never write secrets to logs or metric labels. Config values can appear in process arguments or environment inspection; restrict access and avoid passing credentials on the command line.

## 14. Promotion, Rollback, and Traceability

A release can be described by a triad:

- Application/container image digest.
- Runtime base/JDK version and image digest.
- Deployment configuration version or hash.

When promoting staging to production, keep the image digest identical and switch configuration references per environment. Record applied manifests so the exact configuration of every release is known.

Rollback must restore both the image and compatible configuration. If database schemas underwent non-backward-compatible migrations, rolling back the old image alone may be insufficient; deployment plans must account for migrations and external state.

### 14.1. Release Manifest

Release metadata can record:

~~~yaml
release:
  applicationVersion: "2.4.1"
  imageDigest: "sha256:..."
  runtime:
    vendor: "Eclipse Temurin"
    javaVersion: "21"
    baseImageDigest: "sha256:..."
  configuration:
    configVersion: "orders-api-config-v3"
    secretVersion: "orders-db-credentials-v7"
  sourceRevision: "git-commit-id"
~~~

This is an example traceability manifest; never store real secret values in this file. Record only identifiers/versions issued by the secret manager.

## 15. Repeatable Packaging and Deployment Workflow

1. Lock JDK, build tools, and dependency versions.
2. Build the application artifact once from a source revision.
3. Run unit, integration, and security tests.
4. Build the chosen runtime image, checking modules/native dependencies.
5. Package the container image and scan components.
6. Push the image, capturing digest, SBOM, and build provenance.
7. Create separate deployment configs for dev/staging/prod.
8. Supply secrets via a secret manager, never inside images.
9. Deploy the exact digest to staging, verifying startup/readiness and smoke tests.
10. Promote that exact digest to production with the production config version.
11. Monitor metrics, logs, and GC/JFR as needed.
12. Archive the release manifest and prepare image/config rollback.

~~~mermaid
flowchart TD
    A[Source revision] --> B[Build artifact]
    B --> C[Test and scan]
    C --> D[Package runtime + app image]
    D --> E[Push image and pin digest]
    E --> F[Deploy staging + staging config]
    F --> G[Smoke and release checks]
    G --> H{Meets criteria?}
    H -->|No| I[Fix or rollback]
    H -->|Yes| J[Promote same digest + production config]
    J --> K[Observe and record release]
~~~

## 16. Common Failures When Separating Artifact, Runtime, and Config

| Symptom | Possible cause | Check approach |
|---|---|---|
| Runs in staging, fails in production | Different config/schema/secret or permissions | Compare config versions and startup validation |
| Pod runs stale image | Mutable tag or manifest digest not updated | Inspect `imageID` and rollout history |
| JVM ignores JVM flags | Misnamed env var, launcher does not forward, or bad quoting | Process command line, startup log, JDK docs |
| Secret updated, app still uses old credential | Env read only at process start or app lacks file reload | Pod restart, secret mount, and reload mechanism |
| ConfigMap edited, pods do not roll out | No checksum/version in Pod template | Deployment diff and config reference |
| App cannot read config | Mount path/user/permissions or file format | Container filesystem and validation errors |
| Container exits immediately on deploy | Wrong entrypoint, JVM cannot find JAR, or missing module | Container logs, command, runtime module list |
| `SIGTERM` does not stop JVM cleanly | Shell wrapper fails to forward signal or hanging shutdown hook | PID 1, termination logs, grace period |
| Small runtime image lacks diagnostics | Stripped `jcmd`/JFR/JMX modules or tools | Runtime module list and diagnostic procedures |
| Image rolled back, errors persist | Incompatible config/schema/secret changes | Release manifest, migrations, and config history |

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Each environment needs its own compiled JAR | Usually the same artifact can be promoted while swapping deployment config |
| The runtime image is the application artifact | Runtime provides JVM/modules/OS libraries; application artifact contains app code |
| ConfigMaps are fine for storing passwords | ConfigMaps are for non-secret data; use Secrets/secret managers |
| Base64 in Kubernetes Secrets is encryption | Base64 is only encoding; encryption at rest and RBAC are required |
| Changing an env var in a Pod updates running processes automatically | Processes typically read env at creation; restart/rollout is needed |
| Versioned image tags are always immutable | Registries may allow tag overwrites; digests identify exact content |
| JVM flags should be compiled into the JAR | Many flags depend on resource limits and environment, so they belong in deployment config |
| Minimal runtime is always better | Balance size, module compatibility, diagnostics, and native dependencies |
| Readiness and liveness serve the same purpose | Readiness controls traffic; liveness controls restarts |
| Rollback only requires changing the image tag | Compatible configuration must be restored and migrations/external state considered |

## 18. Self-Check Questions

1. Distinguish application artifact, runtime image, and deployment configuration.
2. Why does "build once, promote many" improve release traceability?
3. Which factors must be locked for reproducible artifact builds?
4. When should you use a full JDK vs. considering a `jlink` runtime?
5. Why shouldn't endpoints and secrets be embedded inside the application image?
6. Distinguish ConfigMaps from Secrets; does base64 protect secrets?
7. How do environment variables and mounted config files differ in update lifecycle?
8. Why should image digests be pinned rather than relying solely on mutable tags?
9. Where should JVM options be supplied, and how should memory headroom be budgeted?
10. How do readiness, liveness, and startup probes differ?
11. How do you design graceful shutdown for a JVM inside a container?
12. What information should a release manifest record for rollback and auditing?

## 19. Key Takeaways

Java packaging should separate application artifacts, runtime images, and deployment configuration. Artifacts are built and tested once; runtime images define the JDK/modules/OS libraries; deployment configs supply environment-specific endpoints, JVM options, resource limits, probes, and secrets. Keep images immutable via digests, deliver secrets through secret managers or properly RBAC/encrypted Secrets, validate config before readiness, and version configs. Verify the final image, signal handling, diagnostics, and resource limits. During promotion or rollback, trace image digest, runtime version, config version, and external state together so you know exactly what each instance runs.
