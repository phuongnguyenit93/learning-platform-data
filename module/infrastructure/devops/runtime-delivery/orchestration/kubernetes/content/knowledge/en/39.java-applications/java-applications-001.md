# Preparing a Java Image Running as a Non-Privileged User

## Objective

In the **Java Applications** chapter, an application that runs on a developer machine is not yet ready for safe deployment on Kubernetes. The image must contain the right Java runtime, an executable JAR file, files with appropriate access permissions, and configuration so the process **does not run as UID 0 (root)**. When placed into a Pod, the image must also satisfy constraints regarding the filesystem, memory, health checks, logging, and security policies.

This lesson fits within the scope of the Kubernetes module: deploying Pods/Deployments/Services according to **desired state**, operating, and safely troubleshooting workloads. After this lesson, you will be able to:

- Explain why a non-privileged user is needed at both the **image layer** and the **Pod securityContext layer**.
- Create a multi-stage Dockerfile for a Java application, copying only the JRE and required artifact into the runtime image.
- Use explicit numeric UID/GID, `COPY --chown`, and least-privilege file permissions to run the application without root.
- Combine `runAsNonRoot`, `runAsUser`, `runAsGroup`, `allowPrivilegeEscalation: false`, `capabilities.drop`, `seccompProfile`, and `readOnlyRootFilesystem`.
- Understand how the JVM interacts with cgroup memory limits, `JAVA_TOOL_OPTIONS`, temporary directories, and writable volumes when needed.
- Verify the image and running Pod with read-only commands, and troubleshoot permission, probe, JAR, startup, and OOM errors.
- Build a workflow of build -> scan -> local test -> deploy -> observe -> verify without granting root privileges to arbitrarily fix errors.

## 1. Why Should Java Applications Not Run as Root?

By default, many base images/containers may start processes under UID 0 if the Dockerfile does not declare `USER` or the platform does not enforce another identity. UID 0 inside a container is **not completely synonymous** with unrestricted root on the host, because namespaces, capabilities, seccomp, and runtime configurations still apply. However, excess privileges can amplify the impact if the application is exploited, especially when sensitive mounts, host permissions, or loose container configurations are present.

```mermaid
flowchart LR
    A["Java / Maven Source"] --> B["Builder image with JDK"]
    B --> C["Packaged JAR"]
    C --> D["Runtime image with JRE<br/>UID/GID 10001"]
    D --> E["Kubernetes Pod<br/>runAsNonRoot, readonly rootfs"]
    E --> F["Java process serving<br/>on port 8080"]
```

**Defense in depth** has multiple layers:

| Layer | Measure | Effect |
| --- | --- | --- |
| Build | Multi-stage; copy only the runtime artifact | Reduces compilers and unnecessary data in the final image |
| Image | `USER 10001:10001` | Sets the default process identity to run without root |
| Filesystem | `COPY --chown`, minimal permissions | Does not need root to read the JAR/configuration |
| Pod | `runAsNonRoot: true`, `runAsUser`, `runAsGroup` | Requires Kubernetes to run the container with an appropriate identity |
| Runtime | `allowPrivilegeEscalation: false`, drop Linux capabilities | Restricts privilege escalation paths inside the container |
| Kernel | `seccompProfile: RuntimeDefault` | Reduces the set of syscalls allowed according to the runtime profile |
| Root filesystem | `readOnlyRootFilesystem: true` | Reduces the ability to write modifications to the image filesystem |
| Network and API | NetworkPolicy, minimal ServiceAccount | Limits lateral movement and overly broad API permissions |

**No single attribute guarantees a "secure" container.** A non-root user does not prevent library vulnerabilities, leaked credentials, forged images, or application-level exploits. Controls must work together.

### Do Not Confuse Four Types of Identity

- **User inside the container:** UID/GID of the Linux process, determined by the Dockerfile `USER` or Pod `securityContext.runAsUser`.
- **Kubernetes ServiceAccount:** identity used by the Pod to call the Kubernetes API, controlled by RBAC; it is **not** the Linux user of the process.
- **CI/registry user:** account that pushes images or runs pipelines; does not determine the application UID at runtime.
- **Cloud/workload identity:** identity for accessing cloud services, independent of whether the process has UID 10001.

A non-root Java process can still hold a ServiceAccount token with overly broad Kubernetes API permissions. If the application does not need to call the Kubernetes API, consider setting `automountServiceAccountToken: false` in the Pod spec.

## 2. Preparing the Application Before Packaging the Image

A good runtime image depends on how the application is packaged. For an executable JAR Java application (such as Spring Boot), verify:

1. **Java version:** bytecode and libraries are compatible with the JRE in the runtime image; for example, both build and runtime use Java 21.
2. **Executable JAR:** the file has an entry point/manifest and packages the required dependencies. A plain JAR missing dependencies may fail to run with `java -jar`.
3. **HTTP port:** the application listens on a non-privileged port, such as `8080`, on `0.0.0.0` (not just `127.0.0.1`) if Services need to reach it from other Pods.
4. **Logs:** prefer stdout/stderr rather than requiring writes to `/var/log` inside the container.
5. **Config and secrets:** received via environment variables, ConfigMap/Secret volumes, or a secret management service, not hardcoded into the JAR/image.
6. **Filesystem:** clearly identify where temporary writes, caches, uploads, heap dumps, and persistent data must go.
7. **Health checks:** provide suitable endpoints for startup, liveness, and readiness if the application serves traffic through a Service.

### Configuring Maven for a Stable Artifact Name

The Dockerfile example below assumes the build produces `target/app.jar`. For a Maven project configured to build an **executable JAR**, you can set the artifact name:

```xml
<build>
    <finalName>app</finalName>
    <plugins>
        <!-- For Spring Boot, ensure the repackage plugin is configured
             according to the project's parent/plugin management. -->
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

This is a **configuration snippet**, not a complete `pom.xml`; the project needs appropriate dependencies, version/parent, or plugin configuration. Run the project build and verify that `target/app.jar` is actually a runnable JAR, not confused with `*-sources.jar`, `*-tests.jar`, or a JAR without a manifest.

If the project uses Gradle, multi-module artifacts, or Spring Boot layered JARs, adjust the `COPY` paths and build stage rather than assuming every project produces `target/app.jar`.

## 3. Multi-Stage Dockerfile with a Non-Root Runtime

The example below uses Maven + Java 21 in the builder stage and only Java 21 JRE at runtime. The image tags are used as **structural examples**; in production workflows, select versions supported by your organization, scan for CVEs, and pin digests per software supply chain policy.

```dockerfile
# Stage 1: build JAR
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Leverage dependency cache if the project has no other structure
COPY pom.xml ./
RUN mvn -B -ntp dependency:go-offline

COPY src ./src
RUN mvn -B -ntp package

# Stage 2: runtime image containing only JRE and artifact
FROM eclipse-temurin:21-jre-jammy AS runtime

# Commands requiring root only run during image build
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /home/app --create-home \
       --shell /usr/sbin/nologin appuser \
    && mkdir -p /opt/app

WORKDIR /opt/app

# JAR belongs to the application user; do not use chmod 777
COPY --from=build --chown=10001:10001 \
     /workspace/target/app.jar /opt/app/app.jar

ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0 -Djava.io.tmpdir=/tmp"

# No root privileges at runtime
USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
```

### 3.1. Explaining Each Choice

| Configuration line | Meaning | Risk avoided |
| --- | --- | --- |
| `FROM maven:... AS build` | Uses an image with JDK/Maven to compile | Avoids putting compilers, source code, and build tools into the final image |
| `FROM eclipse-temurin:21-jre-jammy` | Runtime containing Java to execute the JAR | Reduces components unnecessary for runtime compared to the JDK build image |
| `groupadd`/`useradd` | Creates a Unix identity with fixed UID/GID | Easy to verify and stable when running with Kubernetes |
| `COPY --chown=10001:10001` | JAR is owned by the application user/group | Avoids needing root or `chmod 777` to access the artifact |
| `WORKDIR /opt/app` | Fixed working directory | Does not depend on an arbitrary runtime current directory |
| `USER 10001:10001` | Selects a non-root user in the image | Prevents the process from defaulting to UID 0 |
| `ENTRYPOINT ["java", ...]` | Runs Java directly using exec form | Better propagation of stop signals to the Java process compared to a shell wrapper without `exec` |
| `EXPOSE 8080` | Metadata describing the application port | Does **not** automatically open a port or force the application to listen on 8080 |

`RUN` instructions in the Dockerfile execute at **image build time**, before the `USER` instruction switches the runtime identity. This does not contradict the requirement that "the application runs without root"; what matters is the **final process when the container starts** and that it does not need root to operate.

**Note:** the example builder only copies `pom.xml` and `src`. Multi-module projects, Maven wrapper, `.mvn`, dynamically generated resources, or private repositories will need an adjusted Dockerfile. Do not pass repository credentials directly via `ARG` or `ENV` because they can appear in build/image history; use your build system's secure secrets mechanism.

### 3.2. Why Are Numeric UID/GID Useful?

A Dockerfile can specify `USER appuser`, but when a Pod enables `runAsNonRoot: true`, kubelet must verify that the process does not run as UID 0. Some runtime/image combinations use a username that Kubernetes cannot resolve to a numeric UID, causing a check failure. Using an explicit numeric UID in the image and/or `runAsUser` avoids ambiguity.

UID `10001` is only an example; an organization may specify its own UID range or the platform may assign a **random UID**. On platforms that enforce random UIDs (such as some OpenShift configurations), prepare compatible filesystem and group permissions rather than hardcoding a UID that violates policy.

Do not set `chmod -R 777 /opt/app` to fix permission errors: it opens write access to every user in the container and weakens isolation. For a JAR that only needs read access, standard file permissions `0644` and directory permissions `0755` are usually sufficient; proper ownership also makes control easier.

## 4. Reducing Image Size and Attack Surface

**Multi-stage** is a starting point, not the entirety of supply chain security.

### 4.1. Keep Build Data Out of the Final Image

Use `.dockerignore` to shrink the build context. For example:

```gitignore
.git
.idea
.vscode
target
build
*.log
.env
.env.*
.DS_Store
```

Do not ignore `pom.xml`/`src` because the builder needs them. `.dockerignore` reduces what is sent to the builder; secrets managed in CI environments still require dedicated protection mechanisms.

### 4.2. Pin Base Images and Scan

In production, replace mutable tags with verified digests, as illustrated below:

```dockerfile
FROM eclipse-temurin:21-jre-jammy@sha256:<verified-digest>
```

`<verified-digest>` is a **placeholder**, not a valid digest. Digests can vary by architecture and manifest; CI must verify that the artifact matches the target platform. Retain build provenance, SBOMs, vulnerability scans, and verify image provenance/signatures per policy. Update base images through change management, regression testing, and controlled rollouts—do not treat digest pinning as a reason to skip security updates.

### 4.3. JRE, jlink, and Distroless

You can use a minimal JRE, a runtime built with `jlink`, or a distroless image to reduce components. However:

- `jlink` requires all JDK modules used by the application; missing modules may only surface when exercising a specific feature.
- Distroless images may **lack a shell, `id`, `ps`, or package manager**; `kubectl exec -- sh` will not run. That is not a sign of a broken Pod.
- Debugging must rely on metrics, logs, ephemeral debug containers where permitted, or a separate debug image build.
- Fewer packages in an image do not guarantee zero CVEs or secure configuration.

Choose a runtime strategy based on actual maintenance needs, not just megabyte size.

## 5. Filesystem: Read Permissions, Write Permissions, and JVM Temporary Data

When switching to non-root, the most common error is not that Java fails to start, but that the application tries to **write to a root-owned path**:

| Path/Activity | Actual Need | Preparation Approach |
| --- | --- | --- |
| `/opt/app/app.jar` | Read the JAR file | `COPY --chown`, no write permission needed |
| `/tmp` | Temporary files for Java, Tomcat, multipart uploads, native libraries | Provide a writable volume/tmpfs if root filesystem is read-only |
| `/var/log/...` | Some libraries want to write log files | Prefer stdout/stderr; if a file is required, mount a writable volume |
| `/home/app` or `$HOME` | Libraries writing cache/user preferences | Separate cache area into a writable volume or adjust app config |
| Heap dump and JFR output | JVM incident analysis | Choose an authorized volume/path with size limits and protection policy |
| Persistent business data | Data that must survive Pod recreation | Use PVC/object storage/DB appropriately, do not write to the image writable layer |
| `/etc`, `/usr` | Usually read-only | Do not grant arbitrary write access; config changes should go through volumes/env |

If the Pod uses `readOnlyRootFilesystem: true`, parts of the image will not be writable even if directories are owned by UID 10001. Only mount volumes at locations that **genuinely require writes**.

### 5.1. The JVM Needs a Writable `/tmp`

Some frameworks, the JVM runtime, or third-party libraries require temporary files. For example, if Spring Boot uses an embedded servlet container or multipart file uploads, the temporary directory typically needs write access.

In Kubernetes, you can mount an `emptyDir` at `/tmp`:

```yaml
volumes:
  - name: java-tmp
    emptyDir:
      sizeLimit: 128Mi
containers:
  - name: java-app
    volumeMounts:
      - name: java-tmp
        mountPath: /tmp
```

The YAML above is only a **Pod spec snippet**; the full manifest is provided in Section 7.

`emptyDir` exists for the lifetime of the Pod and is **not persistent storage**. Data is lost when the Pod is deleted; using it for critical data is a design flaw. `sizeLimit` interacts with how kubelet measures and manages ephemeral storage/filesystems; do not treat it as a replacement for Pod resource limits or storage quotas.

If using `emptyDir.medium: Memory`, temporary data uses RAM and can count toward memory usage; consider the memory limit accordingly. With a default disk-backed `emptyDir`, consumed space falls under ephemeral storage, affecting DiskPressure/eviction risk.

### 5.2. When Is `fsGroup` Needed?

`runAsUser` sets the UID, `runAsGroup` sets the primary GID; `fsGroup` helps Kubernetes set group ownership/access permissions for supported volumes, including many scenarios where a Pod needs to write to a volume otherwise owned by root.

For example, a Pod specifying `fsGroup: 10001` can make a mounted writable volume have a group matching the UID 10001 process. However:

- Not all CSI drivers and volume types handle `fsGroup` identically.
- Some volumes require permission control on the storage side or via mount options.
- Recursively changing ownership on large volumes can slow Pod startup; `fsGroupChangePolicy` exists for supported volume types.
- `fsGroup` does **not** make the image filesystem writable when `readOnlyRootFilesystem: true`.

Use `fsGroup` when a volume write need is identified, rather than assigning a value to every Pod out of habit.

## 6. The JVM and Resource Limits in Containers

Modern Java (including HotSpot Java 21 in this example) supports cgroup/container memory awareness. However, **the heap is not all the RAM used by a Java process**.

```mermaid
flowchart TD
    L["Pod/container memory limit"] --> H["Java heap (-Xmx or MaxRAMPercentage)"]
    L --> M["Metaspace + code cache"]
    L --> T["Thread stacks + native allocations"]
    L --> D["Direct buffers / mmap / JNI"]
    L --> O["JVM/runtime and other libraries"]
```

If the container limit is `512Mi` but `-Xmx512m` is set, the process still needs RAM for metaspace, stacks, direct buffers, and native memory; the risk of `OOMKilled` is high. Leave headroom and measure actual usage.

Configuration example:

```bash
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0 -Djava.io.tmpdir=/tmp"
```

If the cgroup memory limit is 512 MiB, a 65% max heap target calculates to approximately **333 MiB**; the actual value can be affected by JVM choices and other flags. The remainder is reserved for non-heap, OS allocations, native memory, and a safety margin. This is only a starting point that must be load tested, not an optimal figure for every application.

| Field/Flag | Role | What to avoid |
| --- | --- | --- |
| `resources.requests.memory` | Used by the scheduler for placement and related mechanisms | It is not the container RAM ceiling |
| `resources.limits.memory` | Container RAM limit enforced by cgroup | Do not set lower than the application's heap + native demand |
| `-XX:MaxRAMPercentage` | Adjusts max heap ratio relative to RAM detected by the JVM | Do not treat the entire percentage as guaranteed RAM capacity |
| `-Xmx` | Specifies a fixed max heap | May not fit if the same image runs with different memory limits |
| `JAVA_TOOL_OPTIONS` | JVM reads JVM options from the environment | Do not put secrets into flags or logs |
| `-Djava.io.tmpdir=/tmp` | Selects temporary file directory | `/tmp` must be writable when root filesystem is read-only |

**There is no standard Node condition `CPUPressure`** equivalent to MemoryPressure/DiskPressure; CPU requests/limits follow different scheduling and throttling mechanisms. Setting CPU limits too low can slow Java startup, cause readiness probe timeouts, or affect GC, but does not by itself cause Pod eviction due to a CPU signal.

### JVM Flags and OOM Incidents

- `OOMKilled` typically appears in `containerStatuses[].lastState.terminated.reason`, though restart policy and Pod phase affect what is displayed.
- A Java `OutOfMemoryError` can occur inside the JVM due to heap/metaspace even when the container has not exceeded its total memory limit; inspect logs/heap metrics.
- Node-pressure eviction due to Node memory shortage is a different mechanism from a single container exceeding its own memory limit.

Do not simply increase `-Xmx` when hitting memory errors. Cross-check cgroup memory usage, Java heap/non-heap, thread count, direct buffers, and application behavior.

## 7. Deployment Manifest Running a Non-Privileged Java Image

Assume the image has been built and pushed to an accessible registry:

```text
registry.example.com/team/java-demo:1.0.0
```

This address is **illustrative**; you must replace it with a real, verified image. In production, prefer pinning the digest instead of relying solely on a mutable tag.

The manifest below applies multiple privilege-reduction measures and provides a writable `/tmp` via `emptyDir`. The health endpoints assume a Spring Boot application with Actuator and liveness/readiness probes enabled, e.g., `management.endpoint.health.probes.enabled=true` where appropriate for the version. If using another application, **update the probe paths/ports** to match the real endpoints.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-demo
  namespace: java-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-demo
  template:
    metadata:
      labels:
        app: java-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: java-demo
          image: registry.example.com/team/java-demo:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          volumeMounts:
            - name: java-tmp
              mountPath: /tmp
      volumes:
        - name: java-tmp
          emptyDir:
            sizeLimit: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: java-demo
  namespace: java-lab
spec:
  selector:
    app: java-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

### 7.1. Choices in the Manifest

| Field | Effect |
| --- | --- |
| `runAsNonRoot: true` | Kubernetes requires the container not to run as root |
| `runAsUser: 10001`, `runAsGroup: 10001` | Matches the UID/GID in the Dockerfile |
| `fsGroup: 10001` | Supports group write access on compatible volume types |
| `allowPrivilegeEscalation: false` | Prevents certain privilege escalation mechanisms via exec in the container |
| `capabilities.drop: [ALL]` | Drops unnecessary Linux capabilities |
| `seccompProfile: RuntimeDefault` | Uses the container runtime's default seccomp profile |
| `readOnlyRootFilesystem: true` | Prevents direct writes to the image filesystem |
| `emptyDir` mounted at `/tmp` | Allows the app to write temporary files without opening up the root filesystem |
| `automountServiceAccountToken: false` | Does not automatically mount a Kubernetes API token into the Pod if the app does not need it |
| `resources` | Allows the scheduler to reserve capacity; caps resource consumption |
| `startupProbe` | Gives the application a startup window before liveness/readiness fully enforce |
| `readinessProbe` | Includes the Pod in the ready backend set only when the app can serve traffic |
| `livenessProbe` | Detects a stuck process/application needing restart per policy |

`readOnlyRootFilesystem` is a hardening measure worth considering, though not automatically supported by all workloads. **Kubernetes Pod Security Standards at the Restricted level** mandate an important set of privilege-reduction settings, though not every field in this table is required by Restricted across all versions. Check the actual policies enforced on your cluster (Pod Security Admission, Gatekeeper/Kyverno, or other tools).

### 7.2. When Not to Use `automountServiceAccountToken: false`?

If the Java application needs to access the Kubernetes API (for example, a custom controller), it needs an authorized authentication method. In that case, you may need a ServiceAccount token with **least-privilege RBAC**, or an approved workload identity mechanism. Do not leave the token enabled by default merely because a Kubernetes client library happens to be in the dependencies.

### 7.3. Differences Between Readiness, Liveness, and Startup

- **Startup probe** is for slow-starting applications; until it succeeds, other probes are not executed under standard Kubernetes probe behavior.
- **Readiness probe** determines whether the Pod is eligible to participate in normal Service backends.
- **Liveness probe** detects a wedged application needing a restart; it should not depend on external services prone to transient failures, otherwise it risks continuous restart loops.

With Spring Boot, Actuator must be declared as a dependency and probe endpoints properly configured. Do not configure a non-existent path and then conclude that a non-root image caused the Pod to stay `Ready=False`. Probes must check **the actual application and port**.

## 8. Build, Test Run, and Verification Workflow

This section outlines a hands-on workflow for a Java project and a lab cluster you are authorized to use. Build/deploy commands **are not executed automatically in this lesson**; adjust image names, namespaces, and configurations to fit your environment.

### 8.1. Build the Artifact and Image

```bash
# Run from the Maven project root where pom.xml and src are located
mvn -B -ntp package

# Verify the expected executable JAR
ls -l target/app.jar

# Build the runtime image
docker build --pull -t java-demo:nonroot .
```

`docker build` may require registry access to pull Maven/Temurin images. If your organization uses a registry mirror or restricts direct Internet access, configure valid repository/proxy settings. Never embed passwords in the Dockerfile.

### 8.2. Verify the Identity Built into the Image

```bash
# Inspect the default user in image metadata
docker image inspect java-demo:nonroot \
  --format '{{.Config.User}}'

# For a runtime image that includes the id utility
docker run --rm \
  --entrypoint /usr/bin/id \
  java-demo:nonroot
```

Expected output: `.Config.User` returns `10001:10001`; `id` reports a non-zero UID. If using distroless or an image without `id`, do not treat `executable file not found` as evidence that the image runs as root; use inspect and verify Pod/runtime details through authorized tools.

### 8.3. Test with a Read-Only Root Filesystem

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --memory=512m \
  -p 8080:8080 \
  java-demo:nonroot
```

Call an application endpoint from another terminal, for example:

```bash
curl -fsS http://localhost:8080/actuator/health/readiness
```

Condition: the application includes Actuator and that path is enabled; otherwise, substitute the project's actual endpoint. If the application needs to write files to a path outside `/tmp`, running with `--read-only` catches the error early. Do not drop `--read-only` in production just to ignore unidentified write requirements.

### 8.4. Deploy to a Lab Cluster

After pushing the scanned image to a registry the cluster can pull from and updating the manifest with the real image:

```bash
# Only create the namespace if you are authorized and control it
kubectl create namespace java-lab

# deployment.yaml is the manifest from Section 7
kubectl apply -f deployment.yaml

kubectl rollout status deployment/java-demo \
  -n java-lab --timeout=180s

kubectl get pods -n java-lab -l app=java-demo -o wide
kubectl get service java-demo -n java-lab
```

Pods may enter `ImagePullBackOff` if the registry is unreachable or an imagePullSecret is missing. That is a registry/credential issue, not caused by `USER 10001`.

### 8.5. Verify Identity and Pod securityContext

```bash
kubectl get deployment java-demo -n java-lab \
  -o jsonpath='{.spec.template.spec.securityContext}{"\n"}'

kubectl get pods -n java-lab -l app=java-demo \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.securityContext.runAsUser}{"\t"}{.status.phase}{"\n"}{end}'

# Replace <pod-name> with the created Pod
kubectl exec -n java-lab <pod-name> -- id
```

With the example Temurin Jammy runtime, `id` is normally available. With images lacking a shell/utilities, use alternative inspection tools or an ephemeral debug container per RBAC permissions; do not alter production images solely to add a shell without assessing the risk.

The expected result is a non-zero UID/GID and a Pod securityContext matching policy. Reading the Pod spec alone does not prove the live process has the expected identity if there are multiple containers or overrides; when checking, target **the right container** using `-c`.

### 8.6. Inspect Logs, Conditions, and Endpoints

```bash
kubectl describe pod <pod-name> -n java-lab

kubectl logs <pod-name> -n java-lab \
  -c java-demo --tail=100 --timestamps=true

kubectl get endpointslices -n java-lab \
  -l kubernetes.io/service-name=java-demo -o yaml

# Test directly through the Service from an authorized client Pod,
# or use port-forward to verify the application
kubectl port-forward -n java-lab service/java-demo 18080:80
```

`port-forward` only tests part of the path and can bypass the Service dataplane; use a synthetic test from a real client if you need to verify the production traffic path. Do not share raw logs containing sensitive information.

### 8.7. Lab Cleanup

```bash
kubectl delete deployment java-demo -n java-lab
kubectl delete service java-demo -n java-lab

# Only delete the namespace if you created it and know no data needs to be kept
kubectl delete namespace java-lab
```

Do not delete production namespaces or resources managed by other teams during lab cleanup.

## 9. Troubleshooting When a Non-Root Image Fails to Run

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| `CreateContainerConfigError`, `runAsNonRoot` cannot verify user | Image declares a user by an unresolvable name or image runs as UID 0 | Check `docker inspect`, Dockerfile `USER`, Pod `runAsUser` |
| `Permission denied` opening JAR or config | File/dir lacks read/execute permission or mount changed ownership | `COPY --chown`, file permissions, volume mount, actual UID/GID |
| `Read-only file system` | Application writes to image filesystem, `/tmp` is not writable | Find path in logs, mount a narrow volume or update the app |
| `Unable to access jarfile` | Wrong JAR path or build artifact missing | Check `COPY`, `WORKDIR`, `ENTRYPOINT`, JAR existence |
| `no main manifest attribute` | Build created a plain JAR instead of an executable JAR | Check Maven/Gradle packaging and appropriate plugin |
| `UnsupportedClassVersionError` | Runtime JRE is older than application bytecode | Align Java build and runtime versions |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing classpath/dependency or missing module in `jlink` image | Check packaging, runtime modules, and build artifact |
| Pod `Running` but `Ready=False` | Wrong readiness path/port or app not ready yet | `describe pod`, logs, probe config, app binding `0.0.0.0` |
| `CrashLoopBackOff` | Java exited due to config, permission, DB/TLS, or startup error | `kubectl logs --previous`, `lastState`, Events |
| `OOMKilled` | Container memory limit insufficient for heap + non-heap, or memory leak | Heap/native metrics, limit, `MaxRAMPercentage`, logs |
| `ImagePullBackOff` | Wrong registry/auth/DNS/image tag | `describe pod`, imagePullSecret, registry |
| Pod rejected by policy | Pod Security Admission or policy engine blocks manifest | API error, securityContext, admission policies |
| Socket/port 8080 unreachable | App only binds 127.0.0.1, wrong Service/targetPort, NetworkPolicy | App config, `ss` if available, Service and EndpointSlice |
| `fsGroup` does not allow writing to PVC | CSI/volume driver, mount mode, other permissions | PV/PVC, driver docs, mount options, volume ownership |

### 9.1. Isolation Sequence

```mermaid
flowchart TD
    A["Pod not running / not Ready"] --> B{"Did API accept Pod?"}
    B -- "No" --> C["Admission, Pod Security,<br/>YAML and RBAC"]
    B -- "Yes" --> D{"Can image be pulled?"}
    D -- "No" --> E["Registry, imagePullSecret, DNS"]
    D -- "Yes" --> F{"Did container start?"}
    F -- "No" --> G["USER/runAsNonRoot, image ENTRYPOINT,<br/>file permissions, JRE"]
    F -- "Yes" --> H{"Does Java keep running?"}
    H -- "No" --> I["Logs/previous, config, JAR,<br/>memory, read-only filesystem"]
    H -- "Yes" --> J{"Are Readiness and Service correct?"}
    J -- "No" --> K["Probe/path/port, EndpointSlice,<br/>app bind address"]
    J -- "Yes" --> L["Verify client-to-endpoint path and SLO"]
```

**Priority order:** read Pod Events -> check image/runtime/identity -> read Java logs -> check readiness status -> inspect Service/EndpointSlice. Do not switch to `USER root` as a knee-jerk reaction when a dependency or config is wrong.

### 9.2. Common Observation Commands

```bash
kubectl get pods -n java-lab -o wide
kubectl describe pod <pod-name> -n java-lab

kubectl logs <pod-name> -n java-lab \
  -c java-demo --tail=200

# When the container has restarted and previous session logs are still retained
kubectl logs <pod-name> -n java-lab \
  -c java-demo --previous --tail=200

kubectl get pod <pod-name> -n java-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" lastReason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}'
```

For multi-container Pods or sidecars, `-c java-demo` must match the actual container name; sidecar logs and application logs may reflect different root causes.

## 10. Real-World Scenarios to Evaluate

### Scenario A — Image Runs Locally, Pod Rejected Due to `runAsNonRoot`

The Dockerfile lacks `USER`, so the runtime defaults to root; it runs fine on a developer's laptop. The cluster enforces a policy requiring non-root, so the Pod fails to start.

Fix: add a specific numeric UID/GID user in the runtime stage, adjust file ownership with `COPY --chown`, and declare Pod `runAsNonRoot/runAsUser`. Verify again with `docker image inspect` and Pod Events. Do not disable security policies to avoid updating the Dockerfile.

### Scenario B — App Runs Normally, Crashes with Read-Only Rootfs

Spring Boot or a library creates temporary files in `/tmp`; the Pod sets `readOnlyRootFilesystem: true` without mounting a writable volume, causing `Read-only file system`.

Fix: identify the exact path needing writes; mount an `emptyDir` at `/tmp`, ensure UID/GID permissions and a size limit. If the app writes caches under `$HOME`, adjust the cache path or provide a dedicated volume. Do not open write access to the entire image filesystem.

### Scenario C — Non-Root Image Fails to Receive HTTP via Service

Java starts cleanly and logs show no exceptions. However, the app is configured with `server.address=127.0.0.1` (e.g., in Spring Boot) inside the container; the Service routes traffic to the Pod IP, so requests from other Pods cannot reach it.

Resolution: configure the app to bind `0.0.0.0` or the appropriate interface address, and verify the readiness endpoint and `Service.targetPort`. This is a networking/config error, **not directly related to UID**.

### Scenario D — Non-Root Reduced, Yet Java Gets OOMKilled

The Dockerfile sets `-Xmx512m` in a container with a 512Mi limit, leaving no memory for metaspace/thread stacks/direct memory. The Pod gets OOMKilled under high load.

Resolution: adjust the heap relative to the actual memory limit, measure non-heap/native usage, and load test. Do not blame read-only rootfs or `runAsNonRoot` for causing OOM.

### Scenario E — Application Uses a PVC with Root-Owned Files

The image already uses UID 10001, but the attached PVC contains files readable/writable only by root. The app reports `Permission denied`. `COPY --chown` only affects files **inside the image**, not existing file permissions on a PVC.

Inspect the PVC/CSI/mount and permission policies, apply `fsGroup` if supported by the driver, or perform a safe ownership migration per runbook. Do not run a privileged `chown -R` initContainer on production data without evaluating size, consistency, and startup duration.

## 11. Pre-Production Checklist for Java Images

| Question | Passing Criterion |
| --- | --- |
| Right Java runtime? | JRE/JDK version compatible with bytecode and libraries |
| Executable build artifact? | JAR has appropriate manifest/dependencies, verified at runtime |
| Minimal runtime image? | No source code, build credentials, or unnecessary tools |
| Truly non-root user? | Dockerfile `USER` and Pod `runAsNonRoot/runAsUser` set; non-zero UID verified |
| Sufficient but not excessive file permissions? | `COPY --chown`, readable JAR/config, no `chmod 777` |
| Filesystem ready for read-only? | Writable volumes provided only at `/tmp` or explicitly needed paths |
| Complete SecurityContext? | No privilege escalation, drop capabilities, seccomp, no sensitive host mounts |
| Is an API token needed? | If not, `automountServiceAccountToken: false`; if yes, least-privilege RBAC |
| CPU/RAM tested? | Requests/limits based on load, heap + native headroom |
| Startup/readiness/liveness accurate? | Probe paths/ports reflect the app, no restart loops |
| Appropriate logs and metrics? | stdout/stderr, JVM memory/GC/CPU, error rate, traces if applicable |
| Image supply chain? | Base image pinned/versioned, CVE scanned, SBOM/provenance, trusted registry |
| Runnable in cluster? | Registry pull, PodSecurity Admission, CNI/DNS, Service/EndpointSlice |
| Rollout/rollback plan? | Deployment strategy, PDB/capacity as appropriate, SLO observation |
| Persistent data safe? | Business data not stored in image layers or `emptyDir` |

The essence of a non-privileged Java image is **separating build privileges from runtime privileges**, reducing the attack surface, and designing **only the exact directories that need write access**. Combining consistent UID/GID, Kubernetes securityContext, resource limits, probes, and application observability yields a workload that fits the desired-state model and is easy to operate without granting root privileges during incidents.

### References

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/)
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker — Dockerfile reference, USER and COPY --chown](https://docs.docker.com/reference/dockerfile/)
- [Eclipse Temurin Container Images](https://github.com/adoptium/containers)
